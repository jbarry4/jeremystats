# Lucidify Rig Kit

This kit puts the Lucidify bridge on the Neuralynx rig PC. The bridge reads Cheetah's live NetCom stream (CSC1–64
plus events) and serves it on TCP port 5150. The lab's receiver, "Lucidify Beta", connects to that port, draws the
traces, the CSD raster and the theta CSD raster live, and sends depth checkpoints back into Cheetah.

## Quick start, for a person

1. Run **`Install Lucidify on this rig (run once).bat`** and say yes to the administrator prompt. It:
   - copies this kit to `C:\Lucidify`;
   - adds one firewall rule (inbound TCP 5150, for `LucidifyBridge.exe` only);
   - puts a **Lucidify Bridge** shortcut on the desktop.
2. Each session:
   1. Start Cheetah and load the **H3** config.
   2. Press Acquire.
   3. Double-click **Lucidify Bridge** on the desktop. It opens minimized and waits for Cheetah if Cheetah is not up
      yet.
3. On the receiver laptop, start Lucidify Beta, choose **Rig (live)** and press **Activate**.
4. To stop, close the bridge window, or run **`Stop Lucidify Bridge.bat`**.
5. **`Check Lucidify.bat`** shows whether everything is in place: Cheetah, the bridge, the firewall rule, the port, and
   who is connected.
6. **`Uninstall Lucidify.bat`** removes everything the installer added.

Nothing here changes Cheetah, its configs or its recordings. The bridge connects as an ordinary NetCom client, the same
way Cheetah's own tools do.

## What we already know about this PC (phase 1, 2026-11-28)

| | |
|---|---|
| Machine | `DESKTOP-TBDKE24`, HP Z4 G4, Xeon W-2104 (4 cores), 7.7 GB RAM, Windows 11 Pro for Workstations |
| Lab LAN address | `Ethernet` = **132.198.72.150**/24, gateway 132.198.72.1, firewall profile Public |
| Digital Lynx link | adapter `DLSX` (fibre), 192.168.3.100; the box is at 192.168.3.10. **Do not touch this adapter.** |
| Licence | Cheetah's licence Host ID is the MAC of the disconnected `Ethernet 2`. **Do not disable or remove it.** |
| Cheetah | 6.4.2, 30 kHz, H3 config `C:\CheetahData\Jeremy\Cheetah2026-06-01_wheel_H3.cfg`; NetCom server always on (TCP 26100/26200) |
| Measured | The bridge on this PC cost 1–2.5% CPU. Cheetah's own CPU did not change (26%). Latency was about 8 ms. There were no gaps. |
| Open questions | CSC59 is wired to AD 60 with its own reference (the receiver treats CSC59 as bad by default). The manipulator readout's make is unknown. |

## How the bridge is run

`Start Lucidify Bridge.bat` runs:

```
bin\LucidifyBridge.exe --server localhost --channels 1-64 --events --allow-recording
                       --listen 0.0.0.0:5150 --token <token.txt> --priority belownormal --stats 30
```

- **`--listen 0.0.0.0:5150`** serves on every interface. The firewall rule, not the bridge, decides who can reach it.
- **`--token`**: a receiver must send `AUTH <token>` first, or it is dropped before any data is sent. The token in
  `token.txt` matches the receiver's `lucidify.json`. This was added to the phase 1 bridge for this kit. The source is
  in `src/`; rebuild it with `src\build.ps1` if you change it.
- **`--allow-recording`** lets the bridge start while Cheetah is already recording. Phase 1 measured no cost to
  Cheetah while recording.
- **Receiver commands:** a receiver can only post depth checkpoints (`POST <text>` → `-PostEvent "<text>" 0 0`) and
  run `-Get…` queries. It cannot start, stop or change Cheetah.
- **Restarts:** the .bat restarts the bridge if it exits, for example when Cheetah closes. Each NetCom connection
  leaves a socket behind in Cheetah (phase 1 saw `CloseWait` sockets and growing port numbers), so the bridge
  should stay connected for a whole session rather than reconnect often. Restarting Cheetah clears them.

## For the agent: the hands-on setup

Work through these with the person at the rig, Cheetah open, **no animal**. Record each result in `SETUP_REPORT.md`.

1. **Check the machine still matches the table above.**
   - Run `tools\check.ps1`, plus `Get-NetIPAddress -AddressFamily IPv4`.
   - Note any change, above all the LAN address. The receiver is configured for 132.198.72.150; if the address has
     changed, the person must update `rig_host` in the receiver's `lucidify.json`.
2. **Install.** Ask the person to run `Install Lucidify on this rig (run once).bat` and accept the administrator
   prompt. Then confirm:
   - `C:\Lucidify` exists;
   - the firewall rule exists (`Check Lucidify.bat`);
   - the desktop shortcut is there.
3. **Start the bridge.**
   1. The person starts Cheetah with the H3 config and presses Acquire.
   2. Start the bridge from the shortcut.
   3. Confirm in its window:
      - `connected: Cheetah ...`;
      - `channel map discovered for 64 streams`;
      - `serving on 0.0.0.0:5150`.
   4. Confirm `Get-NetTCPConnection -LocalPort 5150 -State Listen` shows it.
4. **Connect the receiver.**
   1. The person opens Lucidify Beta on the laptop and activates **Rig (live)**.
   2. On the rig, the bridge window should print `receiver connected: <ip>:<port>`.
   3. Write that IP down: it is the address the laptop presents to the rig.
5. **If it does not connect:**
   1. On the laptop, run `Test rig connection.bat` (or `Test-NetConnection 132.198.72.150 -Port 5150`).
   2. If the TCP test fails while the bridge is listening, the block is on the network path, between the laptop and the
      rig. UVM's network may separate wireless from wired lab subnets.
   3. Check whether the laptop works when wired into the lab LAN, or over the UVM VPN.
   4. Report which of these works. Do not open anything else on the rig to get around it.
6. **Narrow the firewall rule** to the receiver's address from step 4, with the person's approval. The installer allows
   `LocalSubnet, 132.198.0.0/16, 10.0.0.0/8, 172.16.0.0/12`. For example:

   ```
   Set-NetFirewallRule -DisplayName 'Lucidify Bridge (TCP 5150)' -RemoteAddress LocalSubnet,<receiver ip or its /24>
   ```

   Keep a range wide enough that the laptop's address changing (DHCP) does not break it.
7. **Measure** for 60 s while the laptop is drawing:
   - run `tools\cpu_sampler.ps1 -Seconds 60` (Cheetah, LucidifyBridge, machine total);
   - note free RAM;
   - note the bridge's own `late med / p95` lines and `drops`.
8. **Checkpoint round trip.**
   1. The person types a depth in Lucidify Beta and presses Mark.
   2. The bridge window should log `checkpoint from ... -> 0`.
   3. The event should show in Lucidify Beta's "Cheetah events" list.
   4. While only acquiring, it lands in `CheetahLogFile.txt`, not in `Events.nev`.
9. **Optional, only if the person agrees:**
   - **Teams auto-start:** turn it off (Settings → Apps → Startup). Phase 1 found it enabled, and Teams crashes this
     PC.
   - **Cheetah's firewall rules:** narrow them.
     - **The problem:** phase 1 found four rules ("Cheetah 6.4.2 TCP/UDP", "Cheetah 6.3.2 TCP/UDP") that allow
       inbound to `Cheetah.exe` from **any** address on every profile. Anyone who can reach 132.198.72.150 can send
       NetCom commands, including stop recording.
     - **The risk:** the Digital Lynx's data also arrives through these rules. Done wrongly, this stops acquisition.
     - **Steps:**
       1. Back up the policy: `netsh advfirewall export C:\Lucidify\firewall_backup.wfw`.
       2. Set each rule's RemoteAddress to `192.168.3.0/24, LocalSubnet` (plus the receiver's range only if it ever
          needs NetCom directly; with the bridge it does not).
       3. Restart Cheetah, press Acquire and confirm the data still flows and the bridge still connects.
     - **To undo:** `netsh advfirewall import C:\Lucidify\firewall_backup.wfw`.
10. **Write `SETUP_REPORT.md`:**
    - what worked;
    - the receiver's IP;
    - the final firewall scope;
    - the CPU numbers;
    - anything changed, with how to undo it;
    - anything the person must still do.

## Files

| | |
|---|---|
| `Install Lucidify on this rig (run once).bat` | copy to `C:\Lucidify`, firewall rule, desktop shortcut (admin) |
| `Start Lucidify Bridge.bat` | runs the bridge; waits for Cheetah; restarts it if it exits |
| `Stop Lucidify Bridge.bat`, `Check Lucidify.bat`, `Uninstall Lucidify.bat` | as named |
| `bin\` | `LucidifyBridge.exe` (x86, .NET 4.x) plus copies of Neuralynx's `MNetComClient3.dll` / `NetComClient3.dll` (needs the VC++ 2012 x86 runtime, already on this PC) |
| `src\` | the bridge source and `build.ps1` |
| `tools\` | `install.ps1`, `check.ps1`, `cpu_sampler.ps1` |
| `token.txt` | the shared secret; keep it matching the receiver's `lucidify.json` |
