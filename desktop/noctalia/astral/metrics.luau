-- Use the shell's sample cache and the optional package power sample in /run.
local screen = require("./style.luau")
noctalia.setUpdateInterval(2000)

local function packagePower()
  local point = noctalia.state.get("powerLatest")
  if point and point.at and math.abs(os.time() - point.at) <= 6 then
    return string.format("%.1f W", point.watts)
  end
  return nil
end

local function openPower()
  noctalia.togglePanel("iiroan/astral:power")
end

-- Follow the same activity and critical thresholds as the native sysmon widgets.
local limits = {}
local function readLimits()
  for _, key in ipairs({ "cpu_usage", "cpu_temp", "ram_pct" }) do
    local path = "system.monitor." .. key
    limits[key] = {
      start = noctalia.getSetting(path .. "_activity_threshold"),
      high = noctalia.getSetting(path .. "_critical_threshold"),
    }
  end
end
readLimits()

-- Only alert readings override the normal label and meter colors.
local function warningColor(key, value)
  local range = limits[key]
  if not value or not range.high or range.high <= 0 then return nil end
  local red = if noctalia.isDarkMode() then "#ff6e75" else "#cb161d"
  if value >= range.high then return red end
  local start = range.start or range.high
  if value <= start then return nil end

  local base = noctalia.getColor("on_surface") or (if noctalia.isDarkMode() then "#f2f2f2" else "#181818")
  -- A small tint at onset becomes solid red at the critical threshold.
  local amount = 0.25 + 0.75 * (value - start) / (range.high - start)
  local function channel(i)
    local a = tonumber(string.sub(base, i, i + 1), 16)
    local b = tonumber(string.sub(red, i, i + 1), 16)
    return math.round(a + (b - a) * amount)
  end
  return string.format("#%02x%02x%02x", channel(2), channel(4), channel(6))
end

local function label(text, color)
  return ui.label({ text = text, color = color or "on_surface" })
end

local function caption(text)
  return ui.label({ text = text, fontSize = 12.5, color = "on_surface_variant", opacity = 0.82 })
end

-- Each segment covers 10 percentage points, or 10 °C for the temperature.
-- Fade the partially filled segment so even a light CPU load is visible.
local function meter(value, color)
  local segments = {}
  local level = (value or 0) / 10
  for i = 1, 10 do
    local fraction = math.clamp(level - (i - 1), 0, 1)
    segments[i] = ui.box({
      width = if screen.compact then 2 else 2.5, height = 10, radius = 0.6,
      fill = if fraction > 0 then color else "on_surface",
      opacity = 0.16 + 0.84 * fraction,
    })
  end
  return ui.row({ gap = if screen.compact then 1 else 1.1, align = "center" }, segments)
end

-- Keep the next meter still as the previous reading changes digit count.
local readingWidths = { cpu_usage = 114, ram_pct = 141, cpu_temp = 103 }
local wide = screen.width >= 1800
local function reading(mark, key, value, text)
  local color = warningColor(key, value)
  return ui.row({
    width = if wide then readingWidths[key] else nil,
    gap = if screen.compact then 4 else 6, align = "center",
  }, {
    mark, meter(value, color or "on_surface"), label(text, color),
  })
end

function update()
  local data = noctalia.systemStats()
  if not data then
    barWidget.render(label("Monitor off", "on_surface_variant"))
    return
  end
  local cpu, temp = data.cpu.usagePercent, data.cpu.tempC
  local items = {
    ui.box({ width = 1, height = 16, fill = "on_surface", opacity = 0.15 }),
    reading(caption("CPU"), "cpu_usage", cpu, string.format("%.0f%%", cpu)),
    reading(caption("RAM"), "ram_pct", data.ram.usagePercent,
      string.format("%.1f GiB", data.ram.usedMb / 1024)),
    reading(ui.glyph({ name = "temperature", size = 16, color = "on_surface_variant", opacity = 0.82 }), "cpu_temp", temp,
      if temp then string.format("%.0f°C", temp) else "—"),
  }
  local power = packagePower()
  if power and wide then
    table.insert(items, ui.row({ gap = 6, align = "center", height = 26, onClick = openPower,
      tooltip = "CPU package power · Click for history" }, {
      ui.glyph({ name = "bolt", size = 16, color = "on_surface_variant" }), label(power),
    }))
  end
  barWidget.render(ui.row({ align = "center", gap = if wide then 8 elseif screen.compact then 10 else 16 }, items))
  barWidget.setTooltip(if power then "CPU package · " .. power .. " · Right-click for history" else "System monitor")
end

function onConfigChanged() readLimits() end
