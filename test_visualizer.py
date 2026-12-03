from hand_visualizer import HandVisualizer

visualizer = HandVisualizer()

fig = visualizer.create_hand([0, 0, 0, 0, 0])

fig.write_html("hand_test.html", auto_open=True)

print("HAND-X model generated!")