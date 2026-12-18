"""Window-mode test: a 'notes' window with a fake key for 14 s; after 5 s a 'Telegram' window pops on top for 4 s."""
import tkinter as tk, random, string
random.seed(2); al = string.ascii_letters + string.digits; k = "gsk_" + "".join(random.choice(al) for _ in range(30))
r = tk.Tk(); r.title("notes"); r.geometry("900x300+300+300"); tk.Label(r, text="API_KEY=" + k, font=("Consolas", 18)).pack(pady=40); tk.Label(r, text="other text stays visible", font=("Arial", 16)).pack()
def pop():
    w = tk.Toplevel(r); w.title("Telegram - chat"); w.geometry("500x200+500+350"); tk.Label(w, text="PRIVATE MESSAGE", font=("Arial", 24)).pack(pady=40); w.after(4000, w.destroy)
r.after(5000, pop); r.after(14000, r.destroy); r.mainloop()
