"""Small vector marks drawn with Tk canvas primitives."""


def draw_lifeguard_mark(canvas):
    canvas.delete("all")
    canvas.create_polygon(
        22, 2, 39, 8, 37, 25, 32, 33, 22, 42, 12, 33, 7, 25, 5, 8,
        fill="#087e9b",
        outline="#075b78",
        width=2,
    )
    canvas.create_oval(17, 9, 27, 19, fill="#ffffff", outline="")
    canvas.create_line(22, 19, 22, 28, fill="#ffffff", width=3)
    canvas.create_line(22, 21, 14, 26, fill="#ffffff", width=3)
    canvas.create_line(22, 21, 30, 26, fill="#ffffff", width=3)
    canvas.create_line(15, 30, 21, 32, 27, 30, 33, 32, fill="#ffffff", width=2)
    canvas.create_line(14, 35, 20, 37, 26, 35, 32, 37, fill="#8de0ee", width=2)
