import tkinter as tk
from tkinter import messagebox, filedialog, ttk
import serial
from collections import defaultdict
import threading
import time
import csv
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import numpy as np
import os
delay=0.001
# --- Serial Config ---
PORT = 'COM3'       # Change as neededc
BAUDRATE = 115200

class MoistureDataLogger:
    def __init__(self, root):
        self.root = root
        self.root.title("Arduino Moisture Data Logger")
        self.root.geometry("1200x700")
        
        self.is_reading = False
        self.is_paused = False
        self.data = []  # Format: [(timestamp, sample_name, reading, sample_index)]
        self.sample_index = 1  # This is the continuous index for graphing
        self.serial = None
        
        self.setup_ui()
        self.setup_graph()
        
    def setup_ui(self):
        # Main frame
        main_frame = tk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Control panel
        control_frame = tk.Frame(main_frame)
        control_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Sample name input
        name_frame = tk.Frame(control_frame)
        name_frame.pack(fill=tk.X, pady=(0, 10))
        
        tk.Label(name_frame, text="Sample Name:", font=('Arial', 10, 'bold')).pack(side=tk.LEFT)
        self.sample_name_var = tk.StringVar(value="Sample_1")
        self.sample_name_entry = tk.Entry(name_frame, textvariable=self.sample_name_var, width=20)
        self.sample_name_entry.pack(side=tk.LEFT, padx=(10, 0))
        
        # Buttons frame
        buttons_frame = tk.Frame(control_frame)
        buttons_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.start_button = tk.Button(buttons_frame, text="Start Reading", 
                                    command=self.start_reading, width=15, bg='green', fg='white')
        self.start_button.pack(side=tk.LEFT, padx=(0, 5))
        
        self.pause_button = tk.Button(buttons_frame, text="Pause", 
                                    command=self.pause_reading, width=15, bg='orange', 
                                    state='disabled')
        self.pause_button.pack(side=tk.LEFT, padx=5)
        
        self.resume_button = tk.Button(buttons_frame, text="Resume", 
                                     command=self.resume_reading, width=15, bg='blue', 
                                     fg='white', state='disabled')
        self.resume_button.pack(side=tk.LEFT, padx=5)
        
        self.stop_button = tk.Button(buttons_frame, text="Stop & Export", 
                                   command=self.stop_and_export, width=15, bg='red', 
                                   fg='white', state='disabled')
        self.stop_button.pack(side=tk.LEFT, padx=5)
        
        self.clear_button = tk.Button(buttons_frame, text="Clear Data", 
                                    command=self.clear_data, width=15)
        self.clear_button.pack(side=tk.LEFT, padx=5)
        
        # Manual export button
        self.export_button = tk.Button(buttons_frame, text="Export CSV", 
                                     command=self.export_to_csv, width=15, bg='purple', 
                                     fg='white')
        self.export_button.pack(side=tk.LEFT, padx=5)
        
        # Status frame
        status_frame = tk.Frame(control_frame)
        status_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.status_label = tk.Label(status_frame, text="Status: Ready", 
                                   font=('Arial', 10, 'bold'), fg='blue')
        self.status_label.pack(side=tk.LEFT)
        
        self.sample_count_label = tk.Label(status_frame, text="Total Readings: 0", 
                                         font=('Arial', 10), fg='darkblue')
        self.sample_count_label.pack(side=tk.RIGHT)
        
        # Data display and graph container
        content_frame = tk.Frame(main_frame)
        content_frame.pack(fill=tk.BOTH, expand=True)
        
        # Text output (left side)
        text_frame = tk.Frame(content_frame)
        text_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        tk.Label(text_frame, text="Data Log:", font=('Arial', 10, 'bold')).pack(anchor=tk.W)
        
        # Scrollable text widget
        text_scroll_frame = tk.Frame(text_frame)
        text_scroll_frame.pack(fill=tk.BOTH, expand=True)
        
        self.text_output = tk.Text(text_scroll_frame, height=25, width=50)
        scrollbar = tk.Scrollbar(text_scroll_frame, orient=tk.VERTICAL, command=self.text_output.yview)
        self.text_output.configure(yscrollcommand=scrollbar.set)
        
        self.text_output.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Graph frame (right side)
        self.graph_frame = tk.Frame(content_frame)
        self.graph_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=(10, 0))
        
    def setup_graph(self):
        tk.Label(self.graph_frame, text="Real-time Graph:", font=('Arial', 10, 'bold')).pack(anchor=tk.W)
        
        # Create matplotlib figure
        self.fig = Figure(figsize=(7, 8), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.ax.set_title('Moisture Readings vs Sample Index')
        self.ax.set_xlabel('Sample Index')
        self.ax.set_ylabel('Moisture Reading')
        self.ax.grid(True, alpha=0.3)
        
        # Canvas for matplotlib
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.graph_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
    def update_status(self, status, color='blue'):
        self.status_label.config(text=f"Status: {status}", fg=color)
        self.sample_count_label.config(text=f"Total Readings: {len(self.data)}")
        
    def start_reading(self):
        try:
            if self.serial is None or not self.serial.is_open:
                self.serial = serial.Serial(PORT, BAUDRATE, timeout=1)
                time.sleep(2)  # Allow Arduino to reset
            
            self.is_reading = True
            self.is_paused = False
            
            # Update button states
            self.start_button.config(state='disabled')
            self.pause_button.config(state='normal')
            self.resume_button.config(state='disabled')
            self.stop_button.config(state='normal')
            
            self.update_status("Reading...", 'green')
            threading.Thread(target=self.read_serial, daemon=True).start()
            
        except serial.SerialException as e:
            messagebox.showerror("Connection Error", f"Could not connect to {PORT}: {str(e)}")
            self.update_status("Connection Error", 'red')
    
    def pause_reading(self):
        self.is_paused = True
        self.pause_button.config(state='disabled')
        self.resume_button.config(state='normal')
        self.update_status("Paused", 'orange')
        
    def resume_reading(self):
        self.is_paused = False
        self.pause_button.config(state='normal')
        self.resume_button.config(state='disabled')
        self.update_status("Reading...", 'green')
        
    def stop_and_export(self):
        self.is_reading = False
        self.is_paused = False
        
        # Update button states
        self.start_button.config(state='normal')
        self.pause_button.config(state='disabled')
        self.resume_button.config(state='disabled')
        self.stop_button.config(state='disabled')
        
        try:
            if self.serial and self.serial.is_open:
                self.serial.close()
        except:
            pass
            
        self.update_status("Stopped", 'red')
        
        # Auto-export after stopping
        if self.data:
            self.export_to_csv()
        
    def clear_data(self):
        if messagebox.askyesno("Clear Data", "Are you sure you want to clear all data?"):
            self.data.clear()
            self.sample_index = 1
            self.text_output.delete(1.0, tk.END)
            self.update_graph()
            self.update_status("Data Cleared", 'blue')
    
    def read_serial(self):
        while self.is_reading:
            if not self.is_paused:
                try:
                    if self.serial and self.serial.in_waiting > 0:
                        line = self.serial.readline().decode('utf-8').strip()
                        if not line:
                            continue

                        print("Raw:", line)  # Debugging only, can remove later

                        try:
                            moisture_value = float(line)
                        except ValueError:
                            continue  # Skip if not a number

                        timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
                        sample_name = self.sample_name_var.get().strip()

                        if not sample_name:
                            sample_name = f"Sample_{self.sample_index}"

                        self.data.append((timestamp, sample_name, moisture_value, self.sample_index))

                        # Update UI
                        self.text_output.insert(tk.END, f"[{self.sample_index}] {timestamp} - {sample_name}: {moisture_value}\n")
                        self.text_output.see(tk.END)
                        self.update_graph()

                        self.sample_index += 1
                        self.update_status("Reading...", 'green')

                            
                except Exception as e:
                    print(f"Error reading serial data: {e}")
                    self.update_status(f"Read Error: {str(e)}", 'red')
            
            time.sleep(delay)  # Small delay to prevent excessive CPU usage

    def update_graph(self):
        if not self.data:
            return
        
        try:
            self.ax.clear()
            
            # Extract sample indices and readings for plotting
            x_vals = []
            y_vals = []
            # print(self.data)
            for item in self.data:
                sample_index = item[3]  # Use the continuous sample index
                try:
                    reading = float(item[2])  # Convert reading to float
                except ValueError:
                    reading = 0  # Default to 0 if conversion fails
                
                x_vals.append(sample_index)
                y_vals.append(reading)
            
            # Plot all points as a single series
            if x_vals and y_vals:
                self.ax.plot(x_vals, y_vals, marker='o', linestyle='-', color='blue', markersize=4)
            
            self.ax.set_title('Moisture Readings vs Sample Index')
            self.ax.set_xlabel('Sample Index')
            self.ax.set_ylabel('Moisture Reading')
            self.ax.grid(True, alpha=0.3)
            
            # # Set reasonable axis limits
            # if x_vals:
            #     self.ax.set_xlim(min(x_vals) - 1, max(x_vals) + 1)
            # if y_vals:
            #     y_min, y_max = min(y_vals), max(y_vals)
            #     y_range = y_max - y_min if y_max != y_min else 1
            #     self.ax.set_ylim(y_min - y_range * 0.1, y_max + y_range * 0.1)

            self.canvas.draw()
            
        except Exception as e:
            print(f"Error updating graph: {e}")
    
    def export_to_csv(self):
        if not self.data:
            messagebox.showinfo("Info", "No data to save.")
            return
        
        # Create default filename with timestamp
        default_filename = f"moisture_data_{time.strftime('%Y%m%d_%H%M%S')}.csv"
        
        filepath = filedialog.asksaveasfilename(
            defaultextension=".csv", 
            filetypes=[("CSV Files", ".csv"), ("All Files", ".*")],
            initialfile=default_filename,
            title="Save Moisture Data"
        )
        
        if filepath:
            try:
                # Ensure directory exists
                directory = os.path.dirname(filepath)
                if directory and not os.path.exists(directory):
                    os.makedirs(directory)
                
                with open(filepath, mode='w', newline='', encoding='utf-8') as file:
                    writer = csv.writer(file)
                    # Write header
                    writer.writerow(["Timestamp", "Sample_Name", "Reading", "Sample_Index"])
                    # Write data
                    writer.writerows(self.data)
                
                messagebox.showinfo("Success", 
                    f"Data exported successfully!\n\nFile: {filepath}\nTotal samples: {len(self.data)}")
                self.update_status("Data Exported", 'blue')
                
            except PermissionError:
                messagebox.showerror("Export Error", 
                    "Permission denied. The file might be open in another program.\nPlease close it and try again.")
            except Exception as e:
                messagebox.showerror("Export Error", f"Could not save file:\n{str(e)}")
                print(f"Export error details: {e}")

# --- Main App ---
if __name__ == "__main__":
    root = tk.Tk()
    app = MoistureDataLogger(root)
    root.mainloop()
