"""Test helper: shows a fake key in a plain window for 8 s, then a window with a private title for 4 s. Keys are random fakes."""
import tkinter as tk, random, string, sys, time
random.seed(int(sys.argv[1]) if len(sys.argv) > 1 else 1); al = string.ascii_letters + string.digits
k = "sk-" + "".join(random.choice(al) for _ in range(32))
r = tk.Tk(); r.title("notes"); r.geometry("900x200+300+300"); tk.Label(r, text="API_KEY=" + k, font=("Consolas", 18)).pack(pady=40); r.after(8000, r.destroy); r.mainloop()
r = tk.Tk(); r.title("Vault - secrets"); r.geometry("600x200+400+400"); tk.Label(r, text="private window", font=("Arial", 24)).pack(pady=40); r.after(4000, r.destroy); r.mainloop()
