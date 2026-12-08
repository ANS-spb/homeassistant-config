import datetime
from homeassistant.components.recorder import get_instance, history
import homeassistant.util.dt as dt_util
import matplotlib

matplotlib.use("Agg")  # Обязательно для работы без экрана
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from scipy.interpolate import make_interp_spline

# === НАСТРОЙКИ ===
HOURS = 1
OUTPUT_PATH = "/config/www/doserate_graph.png"
TITLE = "Динамика показателей (за 1 час)"
UNIT = "µSv/h"

SENSORS = [
    {
        "entity_id": "sensor.geiger_dose_rate",
        "name": "Гейгер",
        "color": "#00d2ff",
    },
    {
        "entity_id": "sensor.radiacode_dose_rate",
        "name": "Сцинтиллятор",
        "color": "#ff4b8b",
    },
    {
        "entity_id": "sensor.dose_delta",
        "name": "Дельта",
        "color": "#00e676",
    },
]

end_time = dt_util.utcnow()
start_time = end_time - datetime.timedelta(hours=HOURS)
entity_ids = [s["entity_id"] for s in SENSORS]

states_dict = history.get_significant_states(
    hass,
    start_time,
    end_time,
    entity_ids=entity_ids,
    minimal_response=True,
    significant_changes_only=False,
)

plt.rcParams["font.sans-serif"] = "DejaVu Sans"
fig, ax = plt.subplots(figsize=(10, 5), dpi=150)

bg_color = "#161922"
fig.patch.set_facecolor(bg_color)
ax.set_facecolor(bg_color)

all_values = []

for sensor in SENSORS:
    eid = sensor["entity_id"]
    states = states_dict.get(eid, [])
    times, values = [], []

    for state in states:
        try:
            # Поддержка и dict (при minimal_response=True), и объектов State
            raw_val = (
                state["state"] if isinstance(state, dict) else state.state
            )
            raw_time = (
                state["last_changed"]
                if isinstance(state, dict)
                else state.last_changed
            )

            val = float(raw_val)
            if isinstance(raw_time, str):
                dt = dt_util.as_local(dt_util.parse_datetime(raw_time))
            else:
                dt = dt_util.as_local(raw_time)

            times.append(dt)
            values.append(val)
        except (ValueError, TypeError, KeyError):
            continue

    all_values.extend(values)
    label_text = f"{sensor['name']} ({values[-1]:.1f}{UNIT})"

    x_num = mdates.date2num(times)
    _, unique_idx = np.unique(x_num, return_index=True)
    x_num, values = x_num[unique_idx], np.array(values)[unique_idx]

    if len(x_num) > 3:
        x_smooth = np.linspace(x_num.min(), x_num.max(), 200)
        spl = make_interp_spline(x_num, values, k=2)
        y_smooth = spl(x_smooth)
    else:
        x_smooth, y_smooth = x_num, values

    ax.plot(
        x_smooth,
        y_smooth,
        color=sensor["color"],
        linewidth=2.5,
        label=label_text,
        zorder=3,
    )
    ax.fill_between(
        x_smooth,
        y_smooth,
        min(values) - 1,
        color=sensor["color"],
        alpha=0.07,
        zorder=2,
    )
    ax.scatter(x_num[-1], values[-1], color=sensor["color"], s=35, zorder=4)

if all_values:
    ax.grid(True, linestyle="--", linewidth=0.5, color="#2d3343", zorder=1)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    for spine in ["left", "bottom"]:
        ax.spines[spine].set_color("#2d3343")

    ax.tick_params(colors="#8b95a5", labelsize=9)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))

    y_min, y_max = min(all_values), max(all_values)
    margin = max((y_max - y_min) * 0.15, 0.5)
    ax.set_ylim(y_min - margin, y_max + margin)

    plt.title(
        TITLE,
        loc="left",
        color="#ffffff",
        fontsize=13,
        fontweight="bold",
        pad=28,
    )
    legend = ax.legend(
        loc="upper left",
        bbox_to_anchor=(0, 1.09),
        ncol=3,
        frameon=False,
        fontsize=10,
    )
    for text in legend.get_texts():
        text.set_color("#e0e6ed")

    plt.tight_layout()
    plt.savefig(OUTPUT_PATH, facecolor=fig.get_facecolor(), edgecolor="none")

plt.close(fig)
