local plugin = "desktop/noctalia/astral/"
local width, stats, power, row, tooltip = 1280, {
  cpu = { usagePercent = 100 }, ram = { usedMb = 2048, usagePercent = 50 },
}
local function node(spec, children)
  spec.children = children
  return spec
end
ui = { row = node, label = node, glyph = node, box = node }
math.clamp = function(n, low, high) return math.max(low, math.min(n, high)) end
barWidget = {
  outputName = function() return "Virtual-1" end,
  render = function(spec) row = spec.children end,
  setTooltip = function(text) tooltip = text end,
}
noctalia = {
  outputs = function()
    return { { name = "Virtual-1", width = width }, { name = "DP-1", width = 2160 } }
  end,
  setUpdateInterval = function(ms) assert(ms == 2000) end,
  systemStats = function() return stats end,
  getSetting = function() return 90 end,
  isDarkMode = function() return true end,
  state = { get = function() return power end },
}
local layout = dofile(plugin .. "style.luau")
package.loaded["./style.luau"] = layout
dofile(plugin .. "metrics.luau")

-- A small VM has CPU and RAM but no temperature or RAPL sensors.
update()
assert(#row == 3 and tooltip == "System monitor")
assert(#row[2].children == 2 and row[2].children[2].text == "100%")
assert(row[2].children[2].color == "#ff6e75")
assert(row[3].children[2].text == "2.0 GiB")
for _, size in ipairs({ 1024, 1280, 1366, 1440, 1920 }) do
  width = size
  local screen = layout()
  local side = (width - screen.center) / 2
  assert(side >= (size >= 1280 and 540 or 430))
  assert(screen.center >= 3 * screen.step + 80)
  if size == 1366 then assert(screen.segmentWidth == 2) end
end

-- Reuse the same widget after a resize. Preserve real zeroes, meters and watts.
stats.cpu.tempC = 0
power = { at = os.time(), watts = 18.5 }
update()
assert(#row == 5 and #row[2].children[2].children == 10)
assert(row[4].children[3].text == "0°C")
assert(row[5].children[2].text == "18.5 W" and row[5].onClick)
width = 1280
stats.cpu.tempC = 92
update()
assert(#row == 4 and row[4].children[2].color == "#ff6e75")
assert(tooltip:find("18.5 W", 1, true))
