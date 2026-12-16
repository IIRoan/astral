local files, row, tooltip, visible = {}
local path = "/sys/class/power_supply/BAT1/"
noctalia = {
  listDir = function() return { "ADP1", "BAT1" } end,
  fileInfo = function(file) return files[file] end,
  readFile = function(file) return files[file] end,
  getSetting = function(key) assert(key == "battery.warning_threshold") return 15 end,
  setUpdateInterval = function(ms) assert(ms == 5000) end,
}
ui = {
  glyph = function(spec) return spec end,
  label = function(spec) return spec end,
  row = function(spec, children)
    assert(spec.align == "center" and not spec.onClick)
    return children
  end,
}
barWidget = {
  render = function(spec) row = spec end,
  setTooltip = function(text) tooltip = text end,
  setVisible = function(value) visible = value end,
}
dofile("desktop/noctalia/astral/charge.luau")
update()
assert(visible == false)
local function check(percent, status, glyph, color)
  files[path .. "capacity"] = percent .. "\n"
  files[path .. "status"] = status .. "\n"
  update()
  assert(visible and #row == 2)
  local icon, label = row[1], row[2]
  assert(icon.name == glyph and icon.color == (color or "on_surface"))
  assert(label.text == percent .. "%" and label.color == icon.color)
  assert(not icon.onClick and not label.onClick and not icon.tooltip and not label.tooltip)
  assert(tooltip == status .. " · " .. label.text)
end
check(100, "Not charging", "battery-4")
check(100, "Full", "battery-4")
check(75, "Discharging", "battery-3")
check(50, "Discharging", "battery-2")
check(15, "Discharging", "battery-1", "error")
check(0, "Discharging", "battery", "error")
check(9, "Charging", "battery-charging")
files[path .. "capacity"] = nil
onResume()
assert(visible == false)
check(85, "Discharging", "battery-4")
