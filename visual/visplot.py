import json
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import matplotlib
from matplotlib.animation import FFMpegWriter

# -----------------------------
# Load and clean data
# -----------------------------

with open("visual/output.json", "r") as f:
    raw = json.load(f)

# New format: {"labels": [...], "artists": {name: [count per period]}}
# Old format: {name: [count per period]} with no labels
if "artists" in raw:
    labels = raw.get("labels") or []
    raw = raw["artists"]
else:
    labels = []

# Convert to equal-length integer lists
clean = {}
max_len = 0

for artist, values in raw.items():
    vals = [int(v) for v in values]
    clean[artist] = vals
    max_len = max(max_len, len(vals))

for artist in clean:
    if len(clean[artist]) < max_len:
        clean[artist] += [0] * (max_len - len(clean[artist]))

df = pd.DataFrame(clean)
artists = df.columns.tolist()

if len(df) == 0:
    raise SystemExit("No data to plot.")

labels = [str(l) for l in labels][:len(df)]
labels += [f"Period {i + 1}" for i in range(len(labels), len(df))]

# With one period there is nothing to animate: repeat it so the
# video shows a still chart instead of failing.
if len(df) == 1:
    df = pd.concat([df, df], ignore_index=True)
    labels = labels * 2

# -----------------------------
# Animation parameters
# -----------------------------

TOP_N = 10
STEPS_PER_PERIOD = 50      # smoothness
INTERVAL = 30              # speed (ms)
FPS = 30
MAX_SECONDS = 60           # longest video; long time frames move faster instead of getting longer
MIN_STEPS = 5              # never fewer frames than this per period, so it stays smooth

# with many periods (e.g. All Time), use fewer frames per period to stay under MAX_SECONDS
STEPS_PER_PERIOD = max(MIN_STEPS, min(STEPS_PER_PERIOD, (MAX_SECONDS * FPS) // (len(df) - 1)))

# +1 so the last frame shows the final period exactly
total_frames = (len(df) - 1) * STEPS_PER_PERIOD + 1

# -----------------------------
# Stable colors
# -----------------------------

cmap = matplotlib.colormaps["tab20"].resampled(len(artists))
colors = {artist: cmap(i) for i, artist in enumerate(artists)}

# -----------------------------
# Figure setup
# -----------------------------

fig, ax = plt.subplots(figsize=(14, 8))
plt.subplots_adjust(left=0.35)

max_value = max(df.values.max(), 1)
ax.set_xlim(0, max_value * 1.1)
ax.set_ylim(-0.5, TOP_N - 0.5)
ax.invert_yaxis()
ax.set_yticks([])
ax.set_xlabel("Plays")
ax.set_title(labels[0])

# Persistent objects
bars = {}
name_text = {}
value_text = {}

for artist in artists:
    bar = ax.barh(0, 0, color=colors[artist])[0]
    bars[artist] = bar

    name_text[artist] = ax.text(
        0, 0, artist,
        va="center",
        ha="right",
        fontsize=10
    )

    value_text[artist] = ax.text(
        0, 0, "0",
        va="center",
        ha="left",
        fontsize=10
    )

# -----------------------------
# Helpers
# -----------------------------

def get_ranks(values):
    ordered = values.sort_values(ascending=False)
    return {artist: rank for rank, artist in enumerate(ordered.index)}

def interpolate(frame):
    period = frame // STEPS_PER_PERIOD
    step = frame % STEPS_PER_PERIOD
    alpha = step / STEPS_PER_PERIOD

    v0 = df.iloc[period]
    if period + 1 < len(df):
        v1 = df.iloc[period + 1]
    else:  # final frame
        v1 = v0
        alpha = 0

    values = v0 + (v1 - v0) * alpha

    r0 = get_ranks(v0)
    r1 = get_ranks(v1)

    ranks = {
        artist: r0[artist] + (r1[artist] - r0[artist]) * alpha
        for artist in artists
    }

    return values, ranks

# -----------------------------
# Animation update
# -----------------------------

def update(frame):
    values, ranks = interpolate(frame)

    # Show the period the bars are heading towards
    period = min(frame // STEPS_PER_PERIOD + (1 if frame % STEPS_PER_PERIOD else 0), len(df) - 1)
    ax.set_title(labels[period])

    # Determine top N at this moment
    sorted_now = sorted(artists, key=lambda a: values[a], reverse=True)
    top_artists = sorted_now[:TOP_N]

    for artist in artists:
        if artist in top_artists:
            y = ranks[artist]
            width = values[artist]

            bars[artist].set_visible(True)
            bars[artist].set_width(width)
            bars[artist].set_y(y)

            name_text[artist].set_visible(True)
            name_text[artist].set_position((-max_value * 0.02, y))

            value_text[artist].set_visible(True)
            value_text[artist].set_position((width + max_value * 0.01, y))
            value_text[artist].set_text(f"{int(width)}")

        else:
            bars[artist].set_visible(False)
            name_text[artist].set_visible(False)
            value_text[artist].set_visible(False)

    return list(bars.values())
# -----------------------------
# Run animation
# -----------------------------
print("Starting animation...")
ani = FuncAnimation(
    fig,
    update,
    frames=total_frames,
    interval=INTERVAL,
    blit=False
)

#plt.show()

print(f"Saving animation...")


writer = FFMpegWriter(fps=FPS, bitrate=1800)
ani.save("visual/visplot.mp4", writer=writer)