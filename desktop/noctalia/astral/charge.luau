-- The widget owns hover, tooltip and clicks across both the glyph and the label.
local root = "/sys/class/power_supply/"
-- Laptops can have two batteries. "Charging" on either one describes both.
local rank = { Charging = 2, Discharging = 1 }

function update()
  local size, stored, status = 0, 0, nil
  for _, name in ipairs(noctalia.listDir(root) or {}) do
    local function number(file)
      return tonumber(noctalia.readFile(root .. name .. "/" .. file) or "")
    end
    local percent = name:match("^BAT%d+$") and number("capacity")
    if percent and percent >= 0 and percent <= 100 then
      local full = number("energy_full") or number("charge_full") or 1
      size, stored = size + full, stored + full * percent
      local state = (noctalia.readFile(root .. name .. "/status") or ""):match("[^\n]+") or "Battery"
      if not status or (rank[state] or 0) > (rank[status] or 0) then status = state end
    end
  end
  if size <= 0 then
    barWidget.setVisible(false)
    return
  end
  local percent = math.floor(stored / size + 0.5)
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

noctalia.setUpdateInterval(5000)
