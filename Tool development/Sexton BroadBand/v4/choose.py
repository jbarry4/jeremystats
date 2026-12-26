"""Native chooser, called only by an explicit click on this computer."""
if __name__ == "__main__":
    import sys
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    if sys.argv[1] == "folder":
        path = filedialog.askdirectory(parent=root, title="Choose the Neuralynx folder")
    else:
        path = filedialog.askopenfilename(parent=root, title="Choose an interleaved int16 recording or Lucidify snapshot",
                                          filetypes=[("Recording", "*.bin *.dat *.npz")])
    root.destroy()
    sys.stdout.buffer.write(path.encode("utf8"))
