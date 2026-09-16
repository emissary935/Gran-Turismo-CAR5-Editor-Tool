import os
import sys
import struct
import stat
import csv 
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

def get_resource_path(relative_path):
    
    try:
        
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
        
    return os.path.join(base_path, relative_path)


def get_chase_cam_base(file_data):
    if not file_data.startswith(b'CAR5'):
        return None
    
    main_offset = struct.unpack('>I', file_data[0x10:0x14])[0]
    if main_offset == 0 or main_offset >= len(file_data):
        return None
        
    cam_pointer_address = main_offset + 0x44
    if cam_pointer_address + 4 > len(file_data):
        return None
        
    cam_offset = struct.unpack('>I', file_data[cam_pointer_address:cam_pointer_address+4])[0]
    if cam_offset == 0:
        return None
        
    return cam_offset + 0x20

def read_car5_camera(filepath):
    try:
        with open(filepath, 'rb') as f:
            file_data = f.read()
            
        base = get_chase_cam_base(file_data)
        if not base:
            return None

        y = struct.unpack('>f', file_data[base+0x04:base+0x08])[0]
        z = struct.unpack('>f', file_data[base+0x08:base+0x0C])[0]
        yaw = struct.unpack('>f', file_data[base+0x0C:base+0x10])[0] 
        fov = struct.unpack('>f', file_data[base+0x18:base+0x1C])[0]
        
        return {"y": y, "z": z, "yaw": yaw, "fov": fov}
    except Exception:
        return None

def write_car5_camera(filepath, y, z, yaw, fov):
    try:
        if not os.access(filepath, os.W_OK):
            os.chmod(filepath, stat.S_IWRITE)
            
        with open(filepath, 'r+b') as f:
            file_data = f.read()
            
        base = get_chase_cam_base(file_data)
        if not base:
            return False

        
        with open(filepath, 'r+b') as f:
            f.seek(base + 0x04)
            f.write(struct.pack('>f', float(y)))
            f.seek(base + 0x08)
            f.write(struct.pack('>f', float(z)))
            f.seek(base + 0x0C) 
            f.write(struct.pack('>f', float(yaw)))
            f.seek(base + 0x18)
            f.write(struct.pack('>f', float(fov)))
            
        return True
    except Exception as e:
        print(f"Write error on {filepath}: {e}")
        return False


class GT5CameraApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Gran Turismo 5 - CAR5 Edit Tool")
        self.root.geometry("900x550")
        self.root.minsize(900, 550) 
        
        
        self.bg_window = "#2E2E2E"
        self.bg_button = "#4A4A4A"
        self.fg_label = "#F0F0F0"
        self.accent_color = "#e05840"
        self.accent_fg = "#2E2E2E"
        self.active_bg = "#5A5A5A"
        self.active_accent = "#f07550"
        self.entry_bg = "#3E3E3E"
        
        
        style = ttk.Style()
        style.theme_use('clam')
        
        self.root.configure(bg=self.bg_window)
        
        style.configure("TFrame", background=self.bg_window)
        style.configure("TLabel", background=self.bg_window, foreground=self.fg_label, font=("Segoe UI", 10))
        style.configure("TButton", background=self.bg_button, foreground=self.fg_label, padding=5, relief="flat", borderwidth=0, font=("Segoe UI", 9))
        style.map("TButton", background=[("active", self.active_bg)])
        
        
        style.configure("Sort.TButton", background=self.bg_window, foreground=self.fg_label, font=("Segoe UI", 9, "bold"))
        style.map("Sort.TButton", 
                  foreground=[('active', self.accent_color)], 
                  background=[('active', self.bg_window)]) 
        
        self.current_car_name = None
        self.current_car_path = None
        self.car_files = {}
        self.master_car_list = []
        self.car_names_map = {}
        self.official_names_map = {} 
        self.reverse_names_map = {} 
        self.car_heights = {} 
        self.car_lengths = {} 
        self.is_sorted_az = True 
        
        self.load_model_info()

        
        top_frame = ttk.Frame(root)
        top_frame.pack(fill=tk.X, padx=20, pady=(20, 10))
        
        ttk.Label(top_frame, text="Base Path:", font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT)
        self.path_entry = tk.Entry(top_frame, bg=self.entry_bg, fg=self.fg_label, insertbackground=self.fg_label, relief="flat", font=("Segoe UI", 10))
        self.path_entry.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True) 
        ttk.Button(top_frame, text="Browse", command=self.browse_folder).pack(side=tk.LEFT, padx=5)
        ttk.Button(top_frame, text="Rescan", command=self.scan_folder).pack(side=tk.LEFT)

        
        content = ttk.Frame(root)
        content.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 20))
        
        content.columnconfigure(0, weight=6) 
        content.columnconfigure(1, weight=4) 
        content.rowconfigure(0, weight=1)

        
        left_panel = tk.Frame(content, bg=self.bg_window)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 15)) 
        
        
        self.cars_count_label = tk.Label(left_panel, text="Cars (0)", font=("Segoe UI", 11, "bold"), bg=self.bg_window, fg=self.fg_label)
        self.cars_count_label.pack(anchor=tk.W, pady=(0, 5))
        
        filter_frame = tk.Frame(left_panel, bg=self.bg_window)
        filter_frame.pack(fill=tk.X, pady=(0, 5))

        
        tk.Label(filter_frame, text="🔍", bg=self.bg_window, fg=self.fg_label).pack(side=tk.LEFT, padx=(0, 5))

        self.search_var = tk.StringVar()
        self.placeholder_text = "Search for car name..."
        
        search_entry = tk.Entry(filter_frame, textvariable=self.search_var, bg=self.entry_bg, fg="#A0A0A0", insertbackground=self.fg_label, relief="flat", font=("Segoe UI", 10))
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        search_entry.insert(0, self.placeholder_text)
        
        
        def on_focus_in(event):
            if search_entry.get() == self.placeholder_text:
                search_entry.delete(0, tk.END)
                search_entry.config(fg=self.fg_label)
                
        def on_focus_out(event):
            if not search_entry.get():
                search_entry.insert(0, self.placeholder_text)
                search_entry.config(fg="#A0A0A0")
                
        search_entry.bind("<FocusIn>", on_focus_in)
        search_entry.bind("<FocusOut>", on_focus_out)
        self.search_var.trace_add("write", self.update_listbox)

        self.btn_sort = tk.Button(filter_frame, text="A-Z ▼", command=self.toggle_sort, bg=self.bg_window, fg=self.fg_label, relief="flat", borderwidth=0, font=("Segoe UI", 9, "bold"), activebackground=self.bg_window, activeforeground=self.accent_color)
        self.btn_sort.pack(side=tk.RIGHT, padx=(5, 0))

        list_frame = tk.Frame(left_panel, bg=self.bg_window)
        list_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.car_listbox = tk.Listbox(list_frame, yscrollcommand=scrollbar.set, 
                                      font=("Segoe UI", 10), relief="flat", borderwidth=0, highlightthickness=0,
                                      bg="#1E1E1E", fg=self.fg_label, 
                                      selectbackground=self.accent_color, selectforeground="#FFFFFF", activestyle="none")
        self.car_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.car_listbox.yview)
        
        self.car_listbox.bind('<<ListboxSelect>>', self.on_car_select)

        right_panel = tk.Frame(content, bg=self.bg_window)
        right_panel.grid(row=0, column=1, sticky="nsew", padx=(15, 0))
        
        ttk.Label(right_panel, text="Camera Settings", font=("Segoe UI", 11, "bold")).pack(anchor=tk.W, pady=(0, 5))
        
        
        header_container = tk.Frame(right_panel, height=75, bg=self.bg_window)
        header_container.pack(fill=tk.X, pady=(0, 10))
        header_container.pack_propagate(False) 
        
        self.selected_car_label = tk.Label(header_container, text="No car selected", 
                                            font=("Helvetica", 16, "bold"), 
                                            bg=self.bg_window, fg=self.accent_color, 
                                            wraplength=480, justify=tk.LEFT)
        self.selected_car_label.pack(anchor=tk.NW)

        
        self.sub_info_label = tk.Label(header_container, text="", font=("Segoe UI", 9, "italic"), bg=self.bg_window, fg="#A0A0A0")
        self.sub_info_label.pack(anchor=tk.NW, pady=(4, 0))

       
        card_bg = "#242424" 
        param_card = tk.Frame(right_panel, bg=card_bg, bd=0, highlightthickness=1, highlightbackground="#3A3A3A")
        param_card.pack(fill=tk.X, pady=(0, 10))
        
        param_inner = tk.Frame(param_card, bg=card_bg, padx=15, pady=15)
        param_inner.pack(fill=tk.BOTH, expand=True)

        param_inner.columnconfigure(0, weight=1)
        param_inner.columnconfigure(1, weight=1)

        self.vars = {
            "y": tk.StringVar(), "z": tk.StringVar(),
            "yaw": tk.StringVar(), "fov": tk.StringVar()
        }

        tk.Label(param_inner, text="Y (Height)", bg=card_bg, fg="#A0A0A0", font=("Segoe UI", 9)).grid(row=0, column=0, sticky=tk.SW, padx=(0, 10))
        tk.Label(param_inner, text="Yaw", bg=card_bg, fg="#A0A0A0", font=("Segoe UI", 9)).grid(row=0, column=1, sticky=tk.SW, padx=(10, 0))

        tk.Entry(param_inner, textvariable=self.vars["y"], bg=self.entry_bg, fg=self.fg_label, insertbackground=self.fg_label, relief="flat", font=("Segoe UI", 11)).grid(row=1, column=0, padx=(0, 15), pady=(2, 15), sticky="ew", ipady=4)
        tk.Entry(param_inner, textvariable=self.vars["yaw"], bg=self.entry_bg, fg=self.fg_label, insertbackground=self.fg_label, relief="flat", font=("Segoe UI", 11)).grid(row=1, column=1, padx=(10, 0), pady=(2, 15), sticky="ew", ipady=4)

        tk.Label(param_inner, text="Z (Distance)", bg=card_bg, fg="#A0A0A0", font=("Segoe UI", 9)).grid(row=2, column=0, sticky=tk.SW, padx=(0, 10))
        tk.Label(param_inner, text="FOV)", bg=card_bg, fg="#A0A0A0", font=("Segoe UI", 9)).grid(row=2, column=1, sticky=tk.SW, padx=(10, 0))

        tk.Entry(param_inner, textvariable=self.vars["z"], bg=self.entry_bg, fg=self.fg_label, insertbackground=self.fg_label, relief="flat", font=("Segoe UI", 11)).grid(row=3, column=0, padx=(0, 15), pady=(2, 5), sticky="ew", ipady=4)
        tk.Entry(param_inner, textvariable=self.vars["fov"], bg=self.entry_bg, fg=self.fg_label, insertbackground=self.fg_label, relief="flat", font=("Segoe UI", 11)).grid(row=3, column=1, padx=(10, 0), pady=(2, 5), sticky="ew", ipady=4)

        
        tk.Label(right_panel, text="NOTE: Yaw and FOV edits require a specific RPCS3 patch to take effect in-game.", 
                 bg=self.bg_window, fg="#A0A0A0", font=("Segoe UI", 9, "italic")).pack(anchor=tk.W, padx=0, pady=(0, 15))

        

        
        dim_card = tk.Frame(right_panel, bg=card_bg, bd=0, highlightthickness=1, highlightbackground="#3A3A3A")
        dim_card.pack(fill=tk.X, pady=(0, 15))
        
        dim_inner = tk.Frame(dim_card, bg=card_bg, padx=15, pady=15)
        dim_inner.pack(fill=tk.BOTH, expand=True)

        tk.Label(dim_inner, text="Vehicle Dimensions", font=("Segoe UI", 11, "bold"), bg=card_bg, fg=self.fg_label).pack(anchor=tk.W, pady=(0, 10))
        
        self.info_height = tk.StringVar(value="-")
        self.info_length = tk.StringVar(value="-")
        
        data_row = tk.Frame(dim_inner, bg=card_bg)
        data_row.pack(anchor=tk.W)
        
        tk.Label(data_row, text="Height:", bg=card_bg, fg="#A0A0A0", font=("Segoe UI", 10)).pack(side=tk.LEFT)
        tk.Label(data_row, textvariable=self.info_height, bg=card_bg, fg=self.accent_color, font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT, padx=(5, 20))
        
        tk.Label(data_row, text="Length:", bg=card_bg, fg="#A0A0A0", font=("Segoe UI", 10)).pack(side=tk.LEFT)
        tk.Label(data_row, textvariable=self.info_length, bg=card_bg, fg=self.accent_color, font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT, padx=(5, 0))

        
        
        btn_frame = tk.Frame(right_panel, bg=self.bg_window)
        
        btn_frame.pack(fill=tk.X, pady=(15, 0), side=tk.BOTTOM)
        
        self.btn_apply_all = tk.Button(btn_frame, text="Apply to ALL cars", command=self.apply_to_all, 
                                       bg=self.accent_color, fg=self.accent_fg, 
                                       activebackground=self.active_accent, activeforeground=self.accent_fg, 
                                       relief="flat", borderwidth=0, font=("Segoe UI", 9, "bold"), 
                                       padx=10, pady=6, cursor="hand2")
        
        self.btn_apply_all.pack(side=tk.LEFT)

        self.btn_save = tk.Button(btn_frame, text="Save", command=self.save_current, 
                                  bg=self.accent_color, fg=self.accent_fg, 
                                  activebackground=self.active_accent, activeforeground=self.accent_fg,
                                  relief="flat", borderwidth=0, font=("Segoe UI", 9, "bold"), 
                                  width=10, pady=6, cursor="hand2")
        
        self.btn_save.pack(side=tk.RIGHT, padx=(10, 0))

        self.btn_reload = tk.Button(btn_frame, text="Reload", command=self.reload_current,
                                    bg=self.bg_button, fg=self.fg_label,
                                    activebackground=self.active_bg, activeforeground=self.fg_label,
                                    relief="flat", borderwidth=0, font=("Segoe UI", 9, "bold"), 
                                    width=10, pady=6, cursor="hand2")
        
        self.btn_reload.pack(side=tk.RIGHT)
        
        
        def on_enter(e, btn, hover_bg):
            btn['background'] = hover_bg

        def on_leave(e, btn, default_bg):
            btn['background'] = default_bg

        self.btn_apply_all.bind("<Enter>", lambda e: on_enter(e, self.btn_apply_all, self.active_accent))
        self.btn_apply_all.bind("<Leave>", lambda e: on_leave(e, self.btn_apply_all, self.accent_color))
        
        self.btn_save.bind("<Enter>", lambda e: on_enter(e, self.btn_save, self.active_accent))
        self.btn_save.bind("<Leave>", lambda e: on_leave(e, self.btn_save, self.accent_color))
        
        self.btn_reload.bind("<Enter>", lambda e: on_enter(e, self.btn_reload, self.active_bg))
        self.btn_reload.bind("<Leave>", lambda e: on_leave(e, self.btn_reload, self.bg_button))
        

    # --- METHODS --- 
    def toggle_sort(self):
        self.is_sorted_az = not self.is_sorted_az
        if self.is_sorted_az:
            self.btn_sort.config(text="A-Z  ▼")
        else:
            self.btn_sort.config(text="Z-A  ▲")
        self.update_listbox()
        
    def load_model_info(self):
        try:
            
            model_info_path = get_resource_path('MODEL_INFO.csv')
            with open(model_info_path, 'r', encoding='utf-8-sig') as f:
                for line in f:
                    parts = line.strip().split(',')
                    if len(parts) >= 3 and parts[1] != 'Label':
                        self.car_names_map[parts[1]] = parts[2]
        except Exception as e:
            print("MODEL_INFO.csv error:", e)

        try:
            
            car_name_path = get_resource_path('CAR_NAME.csv')
            with open(car_name_path, mode='r', encoding='utf-8-sig') as f:
                next(f) 
                for line in f:
                    parts_left = line.strip().split(',', 2)
                    if len(parts_left) == 3:
                        internal_label = parts_left[1]
                        remainder = parts_left[2]
                        parts_right = remainder.rsplit(',', 2)
                        if len(parts_right) == 3:
                            official_name = parts_right[0].replace('"', '')
                            self.official_names_map[internal_label] = official_name
        except Exception as e:
            print("CAR_NAME.csv error:", e)

        try:
            
            chassis_path = get_resource_path('CHASSIS.csv')
            with open(chassis_path, mode='r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    label = row.get('Label', '')
                    height_str = row.get('height', '0')
                    length_str = row.get('length', '0')
                    
                    if label.startswith('ch_') and label.endswith('_a'):
                        car_name = label[3:-2]
                        try:
                            self.car_heights[car_name] = float(height_str)
                            self.car_lengths[car_name] = float(length_str)
                        except ValueError:
                            pass
        except Exception as e:
            print("CHASSIS.csv error:", e)

    

    def browse_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.path_entry.delete(0, tk.END)
            self.path_entry.insert(0, folder)
            self.scan_folder()

    def scan_folder(self):
        folder = self.path_entry.get()
        if not os.path.isdir(folder):
            return
            
        self.car_files.clear()
        self.master_car_list.clear()
        
        for root_dir, _, files in os.walk(folder):
            for file in files:
                if "." not in file:
                    filepath = os.path.join(root_dir, file)
                    
                    internal_label = self.car_names_map.get(file, file)
                    display_name = self.official_names_map.get(internal_label, internal_label)
                    
                    original_display_name = display_name
                    counter = 1
                    while display_name in self.car_files:
                        display_name = f"{original_display_name} ({counter})"
                        counter += 1
                    
                    self.car_files[display_name] = filepath
                    self.reverse_names_map[display_name] = internal_label
                    self.master_car_list.append(display_name)
                    
        self.update_listbox()

    def update_listbox(self, *args):
        search_query = self.search_var.get()
        
        
        if hasattr(self, 'placeholder_text') and search_query == self.placeholder_text:
            search_query = ""
            
        search_query = search_query.lower()
        self.car_listbox.delete(0, tk.END)
        
        filtered_cars = [car for car in self.master_car_list if search_query in car.lower()]
        
        filtered_cars.sort(reverse=not self.is_sorted_az)
        
        
        self.cars_count_label.config(text=f"Cars ({len(filtered_cars)})")
            
        for idx, car in enumerate(filtered_cars):
            self.car_listbox.insert(tk.END, car)
            
            if idx % 2 == 0:
                self.car_listbox.itemconfigure(idx, background="#1E1E1E")
            else:
                self.car_listbox.itemconfigure(idx, background="#262626")

    def on_car_select(self, event):
        selection = self.car_listbox.curselection()
        if not selection:
            return
            
        self.current_car_name = self.car_listbox.get(selection[0])
        self.current_car_path = self.car_files[self.current_car_name]
        self.reload_current()

    def reload_current(self):
        if not self.current_car_path:
            return
            
        self.selected_car_label.config(text=self.current_car_name)
            
        internal_label = self.reverse_names_map.get(self.current_car_name, self.current_car_name)
        filename = os.path.basename(self.current_car_path)
        
        
        self.sub_info_label.config(text=f"File: {filename}   |   Label: {internal_label}")
        
        h = self.car_heights.get(internal_label)
        l = self.car_lengths.get(internal_label)
        
        self.info_height.set(f"{h / 1000:.2f} m" if h else "Unknown")
        self.info_length.set(f"{l / 1000:.2f} m" if l else "Unknown")
            
        data = read_car5_camera(self.current_car_path)
        if data:
            
            def clean_val(v):
                formatted = f"{round(v, 6):.6f}"
                if '.' in formatted:
                    formatted = formatted.rstrip('0').rstrip('.')
                return formatted if formatted else "0"

            self.vars["y"].set(clean_val(data['y']))
            self.vars["z"].set(clean_val(data['z']))
            self.vars["yaw"].set(clean_val(data['yaw']))
            self.vars["fov"].set(clean_val(data['fov']))
        else:
            messagebox.showwarning("Warning", "Not a valid CAR5 file or Chase camera not found.")
            for var in self.vars.values():
                var.set("")

    def save_current(self):
        if not self.current_car_path:
            return
            
        try:
            y = float(self.vars["y"].get())
            z = float(self.vars["z"].get())
            yaw = float(self.vars["yaw"].get()) 
            fov = float(self.vars["fov"].get())
        except ValueError:
            messagebox.showerror("Error", "Please enter valid numerical values.")
            return

        success = write_car5_camera(self.current_car_path, y, z, yaw, fov)
        if success:
            messagebox.showinfo("Success", "Camera settings saved successfully.")
        else:
            messagebox.showerror("Error", "Failed to write to file. Check if it's locked by another process.")

    def apply_to_all(self):
        if not self.master_car_list:
            messagebox.showwarning("Warning", "No cars loaded.")
            return
            
        try:
            base_y = float(self.vars["y"].get())
            base_z = float(self.vars["z"].get())
            yaw = float(self.vars["yaw"].get())
            fov = float(self.vars["fov"].get())
        except ValueError:
            messagebox.showerror("Error", "Please enter valid numerical values before applying to all.")
            return

        confirm = messagebox.askyesno("Confirm", f"Are you sure you want to apply these camera settings to ALL {len(self.master_car_list)} cars?")
        if not confirm:
            return
            
        if not self.car_heights:
            messagebox.showwarning("Missing Data", "Could not read data from CHASSIS.csv!\nDynamic camera adjustment will be skipped.")
            smart_pos = False
        else:
            smart_pos = messagebox.askyesno("Dynamic camera adjustment", 
                                            "Do you want to automatically adjust the camera for large vehicles (e.g., pickups)?\n\n"
                                            "Cars taller than 1.3m will have Y (height) and Yaw adjusted, with auto-compensation.\n"
                                            "Cars longer than 4.3m will have Z (distance) pushed back.")
            
        success_count = 0
        fail_count = 0
        smart_applied = 0
        
        for display_name in self.master_car_list:
            filepath = self.car_files[display_name]
            
            internal_label = self.reverse_names_map.get(display_name, display_name)
            
            final_y = base_y
            final_z = base_z
            final_yaw = yaw
            
            if smart_pos:
                car_height_mm = self.car_heights.get(internal_label, 1300.0)
                car_length_mm = self.car_lengths.get(internal_label, 4300.0)
                
                adjusted = False
                
                if car_height_mm > 1300.0:
                    extra_h = (car_height_mm - 1300.0) / 1000.0
                    y_shift_from_height = extra_h * 0.75
                    extra_yaw = extra_h * 2.0
                    final_yaw = yaw + extra_yaw
                    y_shift_from_angle = extra_yaw * 0.15
                    final_y = base_y - (y_shift_from_height + y_shift_from_angle)
                    adjusted = True
                    
                if car_length_mm > 4300.0:
                    extra_l = (car_length_mm - 4300.0) / 1000.0
                    final_z = base_z - extra_l 
                    adjusted = True
                    
                if adjusted:
                    smart_applied += 1
                    
            if write_car5_camera(filepath, final_y, final_z, final_yaw, fov):
                success_count += 1
            else:
                fail_count += 1
                
        messagebox.showinfo("Batch Complete", f"Successfully updated {success_count} files.\nFailed: {fail_count}\nDynamically adjusted: {smart_applied} cars.")

if __name__ == "__main__":
    root = tk.Tk()
    app = GT5CameraApp(root)
    root.mainloop()
