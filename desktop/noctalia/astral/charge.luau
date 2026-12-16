-- The widget owns hover, tooltip and clicks across both the glyph and the label.
local root = "/sys/class/power_supply/"
local battery

function update()
  if not battery then
    for _, name in ipairs(noctalia.listDir(root) or {}) do
      if name:match("^BAT%d+$") and noctalia.fileInfo(root .. name .. "/capacity") then
        battery = root .. name .. "/"
        break
      end
    end
  end
  local percent = battery and tonumber(noctalia.readFile(battery .. "capacity") or "")
  if not percent or percent < 0 or percent > 100 then
    battery = nil
    barWidget.setVisible(false)
    return
  end
  local status = (noctalia.readFile(battery .. "status") or ""):match("[^\n]+") or "Battery"
  local level = math.ceil(percent / 25)
  local name = level == 0 and "battery" or "battery-" .. level
  if status == "Charging" then name = "battery-charging" end
  local low = status == "Discharging" and percent <= (noctalia.getSetting("battery.warning_threshold") or 10)
  local color = low and "error" or "on_surface"
  local label = percent .. "%"
  barWidget.render(ui.row({ gap = 6, align = "center" }, {
    ui.glyph({ name = name, size = 19, color = color, opacity = low and 1 or 0.78 }),
    ui.label({ text = label, color = color }),
  }))
  barWidget.setTooltip(status .. " · " .. label)
  barWidget.setVisible(true)
end

function onResume() update() end
noctalia.setUpdateInterval(5000)
