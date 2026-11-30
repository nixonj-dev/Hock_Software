import tkinter as tk
from tkinter import filedialog
from PIL import Image, ImageTk

# --- CONFIGURATION ---
PAPER_WIDTH_MM = 100
PAPER_HEIGHT_MM = 100
# ---------------------

class CoordinateFinder:
    def __init__(self, root):
        self.root = root
        self.root.title("Click on Image to Find Coordinates")

        # 1. Ask user to open an image
        file_path = filedialog.askopenfilename(
            title="Select your Scanned Form Image",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp")]
        )

        if not file_path:
            print("No file selected. Exiting.")
            root.destroy()
            return

        # 2. Load and Prepare Image
        self.original_image = Image.open(file_path)
        self.img_width_px, self.img_height_px = self.original_image.size

        # Resize for display if too big for screen (optional, keeps aspect ratio)
        screen_height = root.winfo_screenheight() - 100
        scale_factor = 1.0
        if self.img_height_px > screen_height:
            scale_factor = screen_height / self.img_height_px
            new_width = int(self.img_width_px * scale_factor)
            new_height = int(self.img_height_px * scale_factor)
            self.display_image = self.original_image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        else:
            self.display_image = self.original_image

        self.tk_image = ImageTk.PhotoImage(self.display_image)

        # 3. Create Canvas
        self.canvas = tk.Canvas(root, width=self.display_image.width, height=self.display_image.height, cursor="cross")
        self.canvas.pack()
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.tk_image)

        # 4. Bind Click Event
        self.canvas.bind("<Button-1>", self.on_click)
        
        # 5. Info Label
        self.label = tk.Label(root, text="Click on a field (Date, Name, etc.) to get coordinates", font=("Arial", 12), bg="yellow")
        self.label.pack(fill=tk.X)

        print("-" * 50)
        print(f"Loaded Image. Paper Size assumed: {PAPER_WIDTH_MM}mm x {PAPER_HEIGHT_MM}mm")
        print("CLICK ON THE IMAGE TO GET COORDINATES:")
        print("-" * 50)

    def on_click(self, event):
        # Get click coordinates relative to the displayed image
        x_click = event.x
        y_click = event.y

        # Calculate ratio based on displayed image size vs real paper size
        width_ratio = PAPER_WIDTH_MM / self.display_image.width
        height_ratio = PAPER_HEIGHT_MM / self.display_image.height

        # Convert to Millimeters
        x_mm = x_click * width_ratio
        y_mm = y_click * height_ratio

        # Format the output code
        # We subtract a tiny bit (approx 2mm) from Y to account for font height alignment (optional)
        css_code = f'<div class="field" style="top: {y_mm:.1f}mm; left: {x_mm:.1f}mm;"> TEXT HERE </div>'
        
        # Update UI and Print
        print(f"Clicked at: {x_mm:.1f}mm, {y_mm:.1f}mm  >>>  {css_code}")
        self.label.config(text=f"Copied to Console: Top: {y_mm:.1f}mm, Left: {x_mm:.1f}mm")
        
        # Draw a small red dot where clicked
        r = 3
        self.canvas.create_oval(x_click-r, y_click-r, x_click+r, y_click+r, fill="red", outline="red")

if __name__ == "__main__":
    root = tk.Tk()
    app = CoordinateFinder(root)
    root.mainloop()