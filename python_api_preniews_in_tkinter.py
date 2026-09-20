from tkinter import *
from tkinter import scrolledtext
from requests import *
import json

def fetch_random_user_api():
    url = "http://localhost/php/index.php"
    response = get(url)
    if response.status_code == 200:
        data = response.json()
        return data
    else:
        return None

def main():
    root = Tk()
    root.title("API Data Viewer")
    root.geometry("900x600")
    root.configure(bg="#f0f0f0")

    # Title
    title_label = Label(root, text="API Data Display", font=("Arial", 18, "bold"), bg="#f0f0f0", fg="#333333")
    title_label.pack(pady=10)

    # Frame for buttons
    button_frame = Frame(root, bg="#f0f0f0")
    button_frame.pack(pady=5)

    # Text widget with scrollbar
    text_frame = Frame(root, bg="#ffffff")
    text_frame.pack(fill=BOTH, expand=True, padx=10, pady=10)

    scrollbar = Scrollbar(text_frame)
    scrollbar.pack(side=RIGHT, fill=Y)

    data_text = scrolledtext.ScrolledText(
        text_frame,
        wrap=WORD,
        font=("Courier", 10),
        bg="#ffffff",
        fg="#333333",
        yscrollcommand=scrollbar.set,
        relief=SUNKEN,
        borderwidth=2
    )
    data_text.pack(fill=BOTH, expand=True, side=LEFT)
    scrollbar.config(command=data_text.yview)

    def display_data():
        data_text.config(state=NORMAL)
        data_text.delete(1.0, END)
        
        data = fetch_random_user_api()
        if data:
            formatted_data = json.dumps(data, indent=2)
            data_text.insert(END, formatted_data)
        else:
            data_text.insert(END, "Error: Could not fetch data from API")
        
        data_text.config(state=DISABLED)

    # Refresh button
    refresh_button = Button(
        button_frame,
        text="Refresh Data",
        command=display_data,
        bg="#4CAF50",
        fg="white",
        font=("Arial", 10, "bold"),
        padx=20,
        pady=8,
        relief=RAISED,
        borderwidth=2
    )
    refresh_button.pack(side=LEFT, padx=5)

    # Clear button
    def clear_data():
        data_text.config(state=NORMAL)
        data_text.delete(1.0, END)
        data_text.config(state=DISABLED)

    clear_button = Button(
        button_frame,
        text="Clear",
        command=clear_data,
        bg="#f44336",
        fg="white",
        font=("Arial", 10, "bold"),
        padx=20,
        pady=8,
        relief=RAISED,
        borderwidth=2
    )
    clear_button.pack(side=LEFT, padx=5)

    # Load data on startup
    display_data()

    root.mainloop()

if __name__ == "__main__":
    main() 