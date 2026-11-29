// Operation Lucidify, route A: a NetCom bridge.
//
// Connects to Cheetah's NetCom server with Neuralynx's own .NET client (MNetComClient3.dll, x86), opens the CSC streams
// (and Events), and re-serves every record over a plain TCP socket so that any receiver (Python, any OS) can read it.
// It also measures, on its own side, how late records arrive (Cheetah sample time against this PC's clock).
//
//   LucidifyBridge.exe [--server localhost] [--channels 1-64] [--listen 127.0.0.1:5150] [--seconds 0]
//                      [--events] [--allow-recording] [--priority belownormal|normal] [--stats 5] [--token <secret>]
//   LucidifyBridge.exe --server localhost --post "Lucidify depth 1250 um"      (one depth checkpoint, then exit)
//   LucidifyBridge.exe --server localhost --info                              (Cheetah facts as JSON, then exit)
//   LucidifyBridge.exe --replay "<session folder>" [--listen ...] [--seconds 60] (no Cheetah: replay .ncs files in real time)
//
// Where to run it:
//   * best: on the receiver (Windows), --server <rig IP>. Then the rig runs nothing new; Cheetah serves NetCom itself.
//   * or:   on the rig at below-normal priority, --listen <rig LAN IP>:5150, for a receiver on any OS.
//
// Wire format to receivers (little-endian). Every frame is a 20-byte header followed by a payload:
//   char[4] "LCF1" | uint8 kind | uint8 0 | uint16 chan | uint32 payload_len | int64 arrival_us
//   kind 1 = CSC record. chan = the CSC number (CSC17 -> 17). payload = the 1044-byte NCS record exactly as in a .ncs file:
//            uint64 timestamp_us, uint32 channel, uint32 sample_freq, uint32 n_valid, int16 samples[512]
//   kind 2 = event. payload = int64 timestamp_us, int16 ttl, int16 event_id, then the event string in UTF-8
//   kind 3 = meta, UTF-8 JSON (sent first to each new receiver: server, state, sampling rate, per-channel facts)
//   kind 4 = reply to a receiver command, UTF-8 text
//   arrival_us = this PC's local wall clock, microseconds since 1970-01-01 local time (Cheetah's own convention),
//                taken in the NetCom callback.
// With --token, a receiver must send "AUTH <secret>" as its first line within 5 s, or it is dropped before any data
// is sent (added 2026-11-28 for Lucidify Beta, so the bridge can listen on the rig's LAN address).
// Receivers may send text lines back:  "POST <text>" -> -PostEvent "<text>" 0 0 ;  "GET -GetSomething args" -> that query.
// Nothing else is accepted from the network: a receiver cannot start, stop or reconfigure Cheetah through this bridge.
//
// Build: receiver\build.ps1 (uses the C# compiler that ships with .NET Framework 4.x; nothing to install).

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using MNetCom;

static class Program
{
    const int RecSize = 1044, Spr = 512, HeaderLen = 20, NcsHeader = 16 * 1024;
    static readonly DateTime Epoch = new DateTime(1970, 1, 1);

    // ---- options
    static string server = "localhost", replay = null, post = null, listen = "127.0.0.1:5150", priority = "belownormal", token = null;
    static List<int> channels = Enumerable.Range(1, 64).ToList();
    static double seconds = 0, statsEvery = 5;
    static bool wantEvents = false, allowRecording = false, infoOnly = false;

    // ---- state
    static MNetComClient client;
    static MNC_CSCCallback cscCb;     // keep delegates referenced so the GC never collects them under NetCom
    static MNC_EVCallback evCb;
    static MNC_ConnectionLostCallback lostCb;
    static readonly BlockingCollection<byte[]> queue = new BlockingCollection<byte[]>(40000);   // ~10 s of 64 channels
    static readonly List<Receiver> receivers = new List<Receiver>();
    static readonly object recvLock = new object(), statLock = new object();
    static volatile bool stopping = false, connectionLost = false;
    static string metaJson = "{}";
    static long clockOffsetUs = 0;     // Cheetah clock minus this PC's clock, from -GetTimestamp round trips

    // ---- statistics (per stats window and for the whole run)
    static long winRecords, winBytes, totRecords, totBytes, totGaps, winGaps, queueDrops, totEvents, maxQueue;
    static readonly List<double> winLat = new List<double>(), allLat = new List<double>();
    static readonly Dictionary<int, ulong> lastTs = new Dictionary<int, ulong>();
    static readonly Dictionary<int, long> perChan = new Dictionary<int, long>();

    sealed class Receiver
    {
        public TcpClient Tcp; public BufferedStream Out; public string Name;
    }

    static int Main(string[] args)
    {
        CultureInfo.DefaultThreadCurrentCulture = CultureInfo.InvariantCulture;
        Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        try { ParseArgs(args); }
        catch (Exception e) { Console.Error.WriteLine("argument error: " + e.Message); return 2; }
        SetPriority();
        Console.CancelKeyPress += (s, e) => { e.Cancel = true; stopping = true; };

        if (replay != null) return RunReplay();

        client = new MNetComClient();
        Log("NetCom client " + client.GetClientVersionString() + "; connecting to " + server + " ...");
        if (!client.ConnectToServer(server)) { Log("could not connect to Cheetah's NetCom server at " + server + " (is Cheetah running? ports 26100/26200)"); return 3; }
        client.SetApplicationName("Lucidify bridge");
        Log("connected: " + client.GetServerApplicationName() + " on " + client.GetServerPCName() + " (" + client.GetServerIPAddress() + ")");

        try
        {
            string state = Query("-GetDASState");
            Log("Cheetah state: " + state);
            if (post != null) return DoPost(post);

            MeasureClockOffset();
            metaJson = BuildMeta(state);
            if (infoOnly) { Console.WriteLine(metaJson); return 0; }

            if (state.IndexOf("Recording", StringComparison.OrdinalIgnoreCase) >= 0 && !allowRecording)
            {
                Log("Cheetah is RECORDING. This test only runs while acquiring without recording. Stopping (use --allow-recording later, on purpose).");
                return 4;
            }
            if (state.IndexOf("Idle", StringComparison.OrdinalIgnoreCase) >= 0)
                Log("note: Cheetah is idle; records will flow once someone presses Acquire.");

            cscCb = new MNC_CSCCallback(OnCsc);
            client.SetCallbackFunctionCSC(cscCb, null);
            lostCb = new MNC_ConnectionLostCallback(o => { connectionLost = true; Log("NetCom connection lost"); });
            client.SetConnectionLostCallbackFunction(lostCb, null);
            if (wantEvents) { evCb = new MNC_EVCallback(OnEvent); client.SetCallbackFunctionEV(evCb, null); }

            int opened = DiscoverChannels(state);
            if (wantEvents && !client.OpenStream("Events")) Log("could not open the Events stream");
            StartServer();      // after discovery, so every receiver gets the channel map in its meta frame
            Log("opened " + opened + " CSC streams" + (wantEvents ? " + Events" : "") + "; serving on " + listen);

            RunLoop();

            foreach (int k in channels) client.CloseStream("CSC" + k);
            if (wantEvents) client.CloseStream("Events");
        }
        finally
        {
            try { client.DisconnectFromServer(); } catch { }
        }
        PrintFinal();
        return 0;
    }

    // ------------------------------------------------------------------ NetCom callbacks (keep them tiny)

    // MNetComClient3 3.1.0 passes a WRONG objectName to the CSC callback (here it looked up the object list at
    // dwChannelNum / 2: CSC1 and CSC2 both arrived as "Analog17"). The record's dwChannelNum is the reliable key: it is
    // the acquisition entity's index in Cheetah (CSC1 = 32 in the H3 config, the same value as in the .ncs records).
    // So the bridge learns dwChannelNum -> CSC number by opening the streams one at a time (see DiscoverChannels).
    static readonly ConcurrentDictionary<string, long> seenNames = new ConcurrentDictionary<string, long>();
    static readonly ConcurrentDictionary<uint, int> chMap = new ConcurrentDictionary<uint, int>();
    static volatile int pendingCsc = 0;
    static readonly AutoResetEvent mapped = new AutoResetEvent(false);
    static long unmapped = 0;

    static void OnCsc(object ctx, MCRRec r, int numRecords, string objectName)
    {
        long arrival = NowUs();
        if (debug) seenNames.AddOrUpdate((objectName ?? "<null>") + " | ch " + r.dwChannelNum + " | n " + numRecords, 1, (k, v) => v + 1);
        int chan;
        if (!chMap.TryGetValue(r.dwChannelNum, out chan))
        {
            int p = pendingCsc;
            if (p != 0 && chMap.TryAdd(r.dwChannelNum, p)) { pendingCsc = 0; chan = p; mapped.Set(); }
            else { Interlocked.Increment(ref unmapped); return; }
        }
        var f = new byte[HeaderLen + RecSize];
        WriteHeader(f, 1, chan, RecSize, arrival);
        int o = HeaderLen;
        PutU64(f, o, r.qwTimeStamp); PutU32(f, o + 8, r.dwChannelNum); PutU32(f, o + 12, r.dwSampleFreq); PutU32(f, o + 16, r.dwNumValidSamples);
        int n = Math.Min(Spr, r.snSamples == null ? 0 : r.snSamples.Length);
        if (n > 0) Buffer.BlockCopy(r.snSamples, 0, f, o + 20, n * 2);
        Account(chan, r.qwTimeStamp, r.dwSampleFreq, r.dwNumValidSamples, arrival, f.Length);
        if (!queue.TryAdd(f)) Interlocked.Increment(ref queueDrops);
    }

    static void OnEvent(object ctx, MEventRec r, int numRecords, string objectName)
    {
        long arrival = NowUs();
        byte[] s = Encoding.UTF8.GetBytes(r.EventString ?? "");
        var f = new byte[HeaderLen + 12 + s.Length];
        WriteHeader(f, 2, 0, 12 + s.Length, arrival);
        PutU64(f, HeaderLen, (ulong)r.qwTimeStamp);
        BitConverter.GetBytes(r.nttl).CopyTo(f, HeaderLen + 8);
        BitConverter.GetBytes(r.nevent_id).CopyTo(f, HeaderLen + 10);
        s.CopyTo(f, HeaderLen + 12);
        Interlocked.Increment(ref totEvents);
        Log("event  ts=" + r.qwTimeStamp + "  ttl=" + r.nttl + "  \"" + r.EventString + "\"");
        queue.TryAdd(f);
    }

    static void Account(int chan, ulong ts, uint fs, uint nv, long arrival, int bytes)
    {
        // lateness of the newest sample in this record: arrival on this PC (moved onto Cheetah's clock) minus its sample time
        double endUs = ts + (fs > 0 ? nv * 1e6 / fs : 0);
        double lateS = (arrival + clockOffsetUs - endUs) / 1e6;
        lock (statLock)
        {
            ulong prev;
            if (lastTs.TryGetValue(chan, out prev) && fs > 0)
            {
                double expect = prev + Spr * 1e6 / fs;
                if (Math.Abs(ts - expect) > 0.5 * Spr * 1e6 / fs) { winGaps++; totGaps++; }
            }
            lastTs[chan] = ts;
            long c; perChan.TryGetValue(chan, out c); perChan[chan] = c + 1;
            winRecords++; totRecords++; winBytes += bytes; totBytes += bytes;
            winLat.Add(lateS);
            if (allLat.Count < 5000000) allLat.Add(lateS);
        }
    }

    static int DiscoverChannels(string state)
    {
        // Fallback map: dwChannelNum = index of the entity among Cheetah's CSC acquisition entities, in creation order.
        var order = new Dictionary<uint, int>();
        var names = new List<string>(); var types = new List<string>();
        if (client.GetDASObjectsAndTypes(ref names, ref types))
        {
            uint idx = 0;
            for (int i = 0; i < names.Count; i++)
            {
                if (types[i].IndexOf("Csc", StringComparison.OrdinalIgnoreCase) < 0) continue;
                var m = Regex.Match(names[i], @"^CSC(\d+)$", RegexOptions.IgnoreCase);
                if (m.Success) order[idx] = int.Parse(m.Groups[1].Value);
                idx++;
            }
            Log("Cheetah lists " + names.Count + " objects, " + idx + " of them CSC entities");
        }
        int opened = 0;
        bool acquiring = state.IndexOf("Acquiring", StringComparison.OrdinalIgnoreCase) >= 0 || state.IndexOf("Recording", StringComparison.OrdinalIgnoreCase) >= 0;
        bool discovered = acquiring;
        foreach (int k in channels)
        {
            if (discovered) { pendingCsc = k; mapped.Reset(); }
            if (!client.OpenStream("CSC" + k)) { Log("could not open stream CSC" + k); pendingCsc = 0; continue; }
            opened++;
            if (discovered && !mapped.WaitOne(1500)) { Log("no record within 1.5 s after opening CSC" + k + "; falling back to creation order"); discovered = false; pendingCsc = 0; }
        }
        if (!discovered)
        {
            chMap.Clear();
            foreach (var kv in order) if (channels.Contains(kv.Value)) chMap[kv.Key] = kv.Value;
            Log("channel map from creation order (" + chMap.Count + " entries)");
        }
        else
        {
            int agree = chMap.Count(kv => order.ContainsKey(kv.Key) && order[kv.Key] == kv.Value);
            Log("channel map discovered for " + chMap.Count + " streams; agrees with Cheetah's creation order for " + agree +
                " (e.g. CSC" + chMap.OrderBy(x => x.Value).First().Value + " = dwChannelNum " + chMap.OrderBy(x => x.Value).First().Key + ")");
        }
        var mapJson = string.Join(", ", chMap.OrderBy(x => x.Value).Select(x => "\"CSC" + x.Value + "\": " + x.Key));
        metaJson = metaJson.Substring(0, metaJson.Length - 1) + ", \"netcom_channel_number\": {" + mapJson + "}}";
        return opened;
    }

    // ------------------------------------------------------------------ serving receivers

    static void StartServer()
    {
        var parts = listen.Split(':');
        var ep = new IPEndPoint(IPAddress.Parse(parts[0]), int.Parse(parts[1]));
        var listener = new TcpListener(ep);
        listener.Start();
        new Thread(() =>
        {
            while (!stopping)
            {
                TcpClient tcp;
                try { tcp = listener.AcceptTcpClient(); } catch { break; }
                new Thread(() => Admit(tcp)) { IsBackground = true, Name = "admit" }.Start();
            }
        }) { IsBackground = true, Name = "accept" }.Start();

        new Thread(() =>
        {
            byte[] f;
            while (!stopping || queue.Count > 0)
            {
                if (!queue.TryTake(out f, 200)) { FlushAll(); continue; }
                long q = queue.Count; if (q > maxQueue) maxQueue = q;
                lock (recvLock)
                {
                    for (int i = receivers.Count - 1; i >= 0; i--)
                    {
                        try { receivers[i].Out.Write(f, 0, f.Length); }
                        catch { Log("receiver gone: " + receivers[i].Name); try { receivers[i].Tcp.Close(); } catch { } receivers.RemoveAt(i); }
                    }
                    if (queue.Count == 0) FlushAllLocked();
                }
            }
            FlushAll();
        }) { IsBackground = true, Name = "writer" }.Start();
    }

    static void Admit(TcpClient tcp)
    {
        string name = "?";
        try
        {
            name = tcp.Client.RemoteEndPoint.ToString();
            tcp.NoDelay = true; tcp.SendBufferSize = 4 << 20;
            var ns = tcp.GetStream();
            var rd = new StreamReader(ns, Encoding.UTF8);
            if (token != null)
            {
                string first = null;
                ns.ReadTimeout = 5000;
                try { first = rd.ReadLine(); } catch { }
                ns.ReadTimeout = Timeout.Infinite;
                if (first == null || first.Trim() != "AUTH " + token)
                {
                    Log("refused " + name + " (missing or wrong token)");
                    tcp.Close();
                    return;
                }
            }
            var rcv = new Receiver { Tcp = tcp, Out = new BufferedStream(ns, 1 << 20), Name = name };
            byte[] meta = Encoding.UTF8.GetBytes(metaJson);
            var mf = new byte[HeaderLen + meta.Length];
            WriteHeader(mf, 3, 0, meta.Length, NowUs()); meta.CopyTo(mf, HeaderLen);
            lock (recvLock) { rcv.Out.Write(mf, 0, mf.Length); rcv.Out.Flush(); receivers.Add(rcv); }
            Log("receiver connected: " + name);
            ReadCommands(rcv, rd);
        }
        catch (Exception e) { Log("receiver " + name + " failed: " + e.Message); try { tcp.Close(); } catch { } }
    }

    static void FlushAll() { lock (recvLock) FlushAllLocked(); }
    static void FlushAllLocked()
    {
        for (int i = receivers.Count - 1; i >= 0; i--)
        {
            try { receivers[i].Out.Flush(); }
            catch { try { receivers[i].Tcp.Close(); } catch { } receivers.RemoveAt(i); }
        }
    }

    static void ReadCommands(Receiver rcv, StreamReader rd)
    {
        try
        {
            string line;
            while ((line = rd.ReadLine()) != null)
            {
                line = line.Trim();
                string reply;
                if (line.StartsWith("POST ", StringComparison.OrdinalIgnoreCase))
                {
                    string text = line.Substring(5).Replace("\"", "'");
                    if (text.Length > 127) text = text.Substring(0, 127);
                    reply = client == null ? "replay mode: no Cheetah to post to" : Query("-PostEvent \"" + text + "\" 0 0");
                    Log("checkpoint from " + rcv.Name + ": \"" + text + "\" -> " + reply);
                }
                else if (line.StartsWith("GET -Get", StringComparison.OrdinalIgnoreCase))
                    reply = client == null ? "replay mode" : Query(line.Substring(4));
                else
                    reply = "refused: only 'POST <text>' and 'GET -Get...' are accepted";
                byte[] b = Encoding.UTF8.GetBytes(reply);
                var f = new byte[HeaderLen + b.Length];
                WriteHeader(f, 4, 0, b.Length, NowUs()); b.CopyTo(f, HeaderLen);
                queue.TryAdd(f);
            }
        }
        catch { }
    }

    // ------------------------------------------------------------------ main loop and statistics

    static void RunLoop()
    {
        var sw = Stopwatch.StartNew();
        var proc = Process.GetCurrentProcess();
        TimeSpan cpu0 = proc.TotalProcessorTime; double t0 = 0;
        double nextStats = statsEvery, nextClock = 30;
        while (!stopping && !connectionLost && (seconds <= 0 || sw.Elapsed.TotalSeconds < seconds))
        {
            Thread.Sleep(100);
            double t = sw.Elapsed.TotalSeconds;
            if (client != null && t >= nextClock) { MeasureClockOffset(); nextClock += 30; }
            if (t >= nextStats)
            {
                proc.Refresh();
                double cpu = (proc.TotalProcessorTime - cpu0).TotalSeconds / (t - t0) / Environment.ProcessorCount * 100;
                cpu0 = proc.TotalProcessorTime; double dt = t - t0; t0 = t;
                long rec, by, gp; double[] lat;
                lock (statLock) { rec = winRecords; by = winBytes; gp = winGaps; lat = winLat.ToArray(); winRecords = winBytes = winGaps = 0; winLat.Clear(); }
                Array.Sort(lat);
                Log(string.Format("{0,6:F0}s  {1,6:F0} rec/s  {2,5:F2} MB/s  late med {3,6:F3}s p95 {4,6:F3}s max {5,6:F3}s  gaps {6}  queue {7}/{8} drops {9}  receivers {10}  bridge CPU {11:F1}%",
                    t, rec / dt, by / dt / 1e6, Q(lat, .5), Q(lat, .95), Q(lat, 1), gp, queue.Count, maxQueue, queueDrops, receivers.Count, cpu));
                nextStats += statsEvery;
            }
        }
        stopping = true;
        Thread.Sleep(500);
    }

    static void PrintFinal()
    {
        double[] lat; lock (statLock) lat = allLat.ToArray();
        Array.Sort(lat);
        var sb = new StringBuilder();
        sb.Append("{\"records\": ").Append(totRecords).Append(", \"MB\": ").Append((totBytes / 1e6).ToString("F2"))
          .Append(", \"channels_seen\": ").Append(perChan.Count)
          .Append(", \"gaps\": ").Append(totGaps).Append(", \"bridge_queue_drops\": ").Append(queueDrops)
          .Append(", \"max_queue\": ").Append(maxQueue).Append(", \"events\": ").Append(totEvents).Append(", \"unmapped_records\": ").Append(unmapped)
          .Append(", \"late_s_median\": ").Append(Q(lat, .5).ToString("F4")).Append(", \"late_s_p95\": ").Append(Q(lat, .95).ToString("F4"))
          .Append(", \"late_s_max\": ").Append(Q(lat, 1).ToString("F4")).Append(", \"clock_offset_us\": ").Append(clockOffsetUs).Append("}");
        Console.WriteLine("FINAL " + sb);
        if (debug) foreach (var kv in seenNames.OrderBy(k => k.Key)) Console.WriteLine("  seen: " + kv.Key + "  x" + kv.Value);
    }
    static bool debug = false;

    static double Q(double[] sorted, double p) { return sorted.Length == 0 ? double.NaN : sorted[Math.Min(sorted.Length - 1, (int)(p * sorted.Length))]; }

    // ------------------------------------------------------------------ Cheetah queries

    static string Query(string cmd)
    {
        string reply = "";
        bool ok;
        try { ok = client.SendCommand(cmd, ref reply); } catch (Exception e) { return "ERROR " + e.Message; }
        return ok ? (reply ?? "").Trim() : "FAILED (" + (reply ?? "") + ")";
    }

    static string Value(string reply)
    {
        // replies are "<error code> <value...>"; error code 0 = success
        var m = Regex.Match(reply, @"^\s*(-?\d+)\s*(.*)$");
        return m.Success && m.Groups[1].Value == "0" ? m.Groups[2].Value.Trim() : null;
    }

    static int DoPost(string text)
    {
        text = text.Replace("\"", "'");
        if (text.Length > 127) text = text.Substring(0, 127);
        long before = NowUs();
        string r = Query("-PostEvent \"" + text + "\" 0 0");
        Log("-PostEvent \"" + text + "\" 0 0  ->  " + r + "   (sent at local " + Iso(before) + ")");
        Log("Cheetah writes it to CheetahLogFile.txt always, and to Events.nev only while recording.");
        return r.StartsWith("0") || r == "" ? 0 : 5;
    }

    static void MeasureClockOffset()
    {
        // offset = Cheetah's clock - this PC's clock, using the midpoint of the fastest of five round trips
        long best = long.MaxValue, off = 0;
        for (int i = 0; i < 5; i++)
        {
            long a = NowUs(); string r = Query("-GetTimestamp"); long b = NowUs();
            string v = Value(r); long ts;
            if (v == null || !long.TryParse(v.Split(' ')[0], out ts)) continue;
            if (b - a < best) { best = b - a; off = ts - (a + b) / 2; }
        }
        if (best == long.MaxValue) { Log("could not read -GetTimestamp; latency is measured against this PC's clock only"); return; }
        clockOffsetUs = off;
        Log(string.Format("clock: Cheetah - this PC = {0:F1} ms (round trip {1:F1} ms)", off / 1000.0, best / 1000.0));
    }

    static string BuildMeta(string state)
    {
        var sb = new StringBuilder("{");
        sb.Append("\"source\": \"netcom\", \"server\": ").Append(Js(server))
          .Append(", \"server_app\": ").Append(Js(client.GetServerApplicationName()))
          .Append(", \"server_pc\": ").Append(Js(client.GetServerPCName()))
          .Append(", \"state\": ").Append(Js(state))
          .Append(", \"_clock_offset_us\": ").Append(clockOffsetUs)
          .Append(", \"das_version\": ").Append(Js(Query("-GetDASVersionNumber")))
          .Append(", \"sample_frequency_system\": ").Append(Js(Query("-GetSampleFrequency AcqSystem1")))
          .Append(", \"data_directory\": ").Append(Js(Query("-GetDataDirectory")))
          .Append(", \"channels\": {");
        bool first = true;
        foreach (int k in channels)
        {
            string n = "CSC" + k;
            if (!first) sb.Append(", "); first = false;
            sb.Append(Js(n)).Append(": {")
              .Append("\"ad_channel\": ").Append(Js(Query("-GetChannelNumber " + n)))
              .Append(", \"voltage_conversion\": ").Append(Js(Query("-GetVoltageConversion " + n)))
              .Append(", \"input_range\": ").Append(Js(Query("-GetInputRange " + n)))
              .Append(", \"inverted\": ").Append(Js(Query("-GetInputInverted " + n)))
              .Append(", \"low_cut\": ").Append(Js(Query("-GetDspLowCutFilterEnabled " + n) + " / " + Query("-GetDspLowCutFrequency " + n)))
              .Append(", \"high_cut\": ").Append(Js(Query("-GetDspHighCutFilterEnabled " + n) + " / " + Query("-GetDspHighCutFrequency " + n)))
              .Append(", \"sample_frequency\": ").Append(Js(Query("-GetSampleFrequency " + n)))
              .Append(", \"subsampling\": ").Append(Js(Query("-GetSubSamplingInterleave " + n)))
              .Append("}");
        }
        sb.Append("}}");
        return sb.ToString();
    }

    // ------------------------------------------------------------------ replay mode (no Cheetah needed)

    static int RunReplay()
    {
        var files = new SortedDictionary<int, string>();
        foreach (var p in Directory.GetFiles(replay, "CSC*.ncs"))
        {
            var m = Regex.Match(Path.GetFileName(p), @"^CSC(\d+)\.ncs$", RegexOptions.IgnoreCase);
            if (m.Success && channels.Contains(int.Parse(m.Groups[1].Value))) files[int.Parse(m.Groups[1].Value)] = p;
        }
        if (files.Count == 0) { Log("no CSCn.ncs files in " + replay); return 3; }
        var heads = files.ToDictionary(kv => kv.Key, kv => ReadHeader(kv.Value));
        var sb = new StringBuilder("{\"source\": \"replay\", \"folder\": ").Append(Js(replay)).Append(", \"channels\": {");
        bool first = true;
        foreach (var kv in heads)
        {
            if (!first) sb.Append(", "); first = false;
            sb.Append(Js("CSC" + kv.Key)).Append(": {");
            sb.Append(string.Join(", ", kv.Value.Where(h => new[] { "ADChannel", "ADBitVolts", "InputInverted", "SamplingFrequency", "DspLowCutFrequency", "DspHighCutFrequency", "InputRange" }.Contains(h.Key))
                                               .Select(h => Js(h.Key) + ": " + Js(h.Value))));
            sb.Append("}");
        }
        metaJson = sb.Append("}}").ToString();
        StartServer();
        Log("replay of " + files.Count + " channels from " + replay + "; serving on " + listen + ". Waiting for a receiver ...");
        while (receivers.Count == 0 && !stopping) Thread.Sleep(100);

        var streams = files.ToDictionary(kv => kv.Key, kv => new FileStream(kv.Value, FileMode.Open, FileAccess.Read, FileShare.ReadWrite, 1 << 16));
        foreach (var s in streams.Values) s.Position = NcsHeader;
        // Cheetah timestamps are rewritten to "now" so that lateness keeps its meaning: a record is due when its last
        // sample would have been acquired, and its arrival is stamped when it is handed to the network.
        ulong firstTs = 0; long startUs = NowUs();
        var buf = new byte[RecSize];
        var sw = Stopwatch.StartNew();
        double nextStats = statsEvery;
        TimeSpan cpu0 = Process.GetCurrentProcess().TotalProcessorTime; double t0 = 0; var proc = Process.GetCurrentProcess();
        long block = 0;
        while (!stopping && (seconds <= 0 || sw.Elapsed.TotalSeconds < seconds))
        {
            bool any = false;
            foreach (var kv in streams)
            {
                if (kv.Value.Read(buf, 0, RecSize) != RecSize) continue;
                any = true;
                ulong ts = BitConverter.ToUInt64(buf, 0); uint fs = BitConverter.ToUInt32(buf, 12), nv = BitConverter.ToUInt32(buf, 16);
                if (firstTs == 0) firstTs = ts;
                ulong newTs = (ulong)startUs + (ts - firstTs);
                long dueUs = (long)newTs + (long)(nv * 1e6 / Math.Max(fs, 1));
                long wait = dueUs - NowUs();
                if (wait > 2000) Thread.Sleep((int)(wait / 1000));
                long arrival = NowUs();
                var f = new byte[HeaderLen + RecSize];
                WriteHeader(f, 1, kv.Key, RecSize, arrival);
                Buffer.BlockCopy(buf, 0, f, HeaderLen, RecSize);
                PutU64(f, HeaderLen, newTs);
                Account(kv.Key, newTs, fs, nv, arrival, f.Length);
                if (!queue.TryAdd(f)) Interlocked.Increment(ref queueDrops);
            }
            if (!any) { Log("end of files"); break; }
            block++;
            double t = sw.Elapsed.TotalSeconds;
            if (t >= nextStats)
            {
                proc.Refresh();
                double cpu = (proc.TotalProcessorTime - cpu0).TotalSeconds / (t - t0) / Environment.ProcessorCount * 100; cpu0 = proc.TotalProcessorTime;
                long rec, by; double[] lat;
                lock (statLock) { rec = winRecords; by = winBytes; lat = winLat.ToArray(); winRecords = winBytes = winGaps = 0; winLat.Clear(); }
                Array.Sort(lat); double dt = t - t0; t0 = t;
                Log(string.Format("{0,6:F0}s  {1,6:F0} rec/s  {2,5:F2} MB/s  late med {3,6:F3}s p95 {4,6:F3}s  queue {5}/{6}  receivers {7}  bridge CPU {8:F1}%",
                    t, rec / dt, by / dt / 1e6, Q(lat, .5), Q(lat, .95), queue.Count, maxQueue, receivers.Count, cpu));
                nextStats += statsEvery;
            }
        }
        stopping = true;
        Thread.Sleep(800);
        foreach (var s in streams.Values) s.Dispose();
        PrintFinal();
        return 0;
    }

    static Dictionary<string, string> ReadHeader(string path)
    {
        var d = new Dictionary<string, string>();
        var b = new byte[NcsHeader];
        using (var fs = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite)) fs.Read(b, 0, b.Length);
        string text = Encoding.GetEncoding(28591).GetString(b).Split('\0')[0];
        foreach (var raw in text.Split('\n'))
        {
            var l = raw.Trim();
            if (!l.StartsWith("-")) continue;
            int sp = l.IndexOf(' ');
            if (sp > 1) d[l.Substring(1, sp - 1)] = l.Substring(sp + 1).Trim();
        }
        return d;
    }

    // ------------------------------------------------------------------ helpers

    static void ParseArgs(string[] a)
    {
        for (int i = 0; i < a.Length; i++)
        {
            string k = a[i].ToLowerInvariant();
            Func<string> next = () => { if (i + 1 >= a.Length) throw new ArgumentException(k + " needs a value"); return a[++i]; };
            switch (k)
            {
                case "--server": server = next(); break;
                case "--channels": channels = ParseRange(next()); break;
                case "--listen": listen = next(); break;
                case "--seconds": seconds = double.Parse(next(), CultureInfo.InvariantCulture); break;
                case "--stats": statsEvery = double.Parse(next(), CultureInfo.InvariantCulture); break;
                case "--events": wantEvents = true; break;
                case "--allow-recording": allowRecording = true; break;
                case "--priority": priority = next().ToLowerInvariant(); break;
                case "--post": post = next(); break;
                case "--info": infoOnly = true; break;
                case "--debug": debug = true; break;
                case "--replay": replay = next(); break;
                case "--token": token = next(); break;
                case "-h": case "--help":
                    Console.WriteLine("LucidifyBridge [--server host] [--channels 1-64] [--listen ip:port] [--seconds N] [--events] [--allow-recording]\n" +
                                      "               [--priority belownormal|normal|idle] [--stats N] [--token secret] | --post \"text\" | --info | --replay <session folder>");
                    Environment.Exit(0); break;
                default: throw new ArgumentException("unknown option " + a[i]);
            }
        }
    }

    static List<int> ParseRange(string spec)
    {
        var o = new List<int>();
        foreach (var part in spec.Split(','))
        {
            var ab = part.Split('-');
            int lo = int.Parse(ab[0]), hi = ab.Length > 1 ? int.Parse(ab[1]) : lo;
            for (int x = lo; x <= hi; x++) o.Add(x);
        }
        return o;
    }

    static void SetPriority()
    {
        try
        {
            Process.GetCurrentProcess().PriorityClass = priority == "normal" ? ProcessPriorityClass.Normal
                : priority == "idle" ? ProcessPriorityClass.Idle : ProcessPriorityClass.BelowNormal;
        }
        catch { }
    }

    static int ChanFromName(string name)
    {
        var m = Regex.Match(name ?? "", @"(\d+)$");
        return m.Success ? int.Parse(m.Groups[1].Value) : 0;
    }

    static long NowUs() { return (DateTime.Now - Epoch).Ticks / 10; }   // local time, like Cheetah's timestamps
    static string Iso(long us) { return Epoch.AddTicks(us * 10).ToString("yyyy-MM-dd HH:mm:ss.fff"); }

    static void WriteHeader(byte[] f, byte kind, int chan, int len, long arrival)
    {
        f[0] = (byte)'L'; f[1] = (byte)'C'; f[2] = (byte)'F'; f[3] = (byte)'1';
        f[4] = kind; f[5] = 0;
        f[6] = (byte)(chan & 0xFF); f[7] = (byte)((chan >> 8) & 0xFF);
        PutU32(f, 8, (uint)len);
        PutU64(f, 12, (ulong)arrival);
    }

    static void PutU32(byte[] b, int o, uint v) { b[o] = (byte)v; b[o + 1] = (byte)(v >> 8); b[o + 2] = (byte)(v >> 16); b[o + 3] = (byte)(v >> 24); }
    static void PutU64(byte[] b, int o, ulong v) { for (int i = 0; i < 8; i++) b[o + i] = (byte)(v >> (8 * i)); }
    static string Js(string s) { return "\"" + (s ?? "").Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\r", " ").Replace("\n", " ") + "\""; }
    static void Log(string s) { Console.WriteLine(DateTime.Now.ToString("HH:mm:ss.fff") + "  " + s); }
}
