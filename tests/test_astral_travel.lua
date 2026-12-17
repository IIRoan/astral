local uuid = "11111111-2222-3333-4444-555555555555"
local cmd = "quiet rd.luks.uuid=luks-" .. uuid
local visible, icon, tooltip, present
noctalia = {
  getenv = function(key) if key == "HOME" then return "/home/test" end end,
  readFile = function(path) assert(path == "/proc/cmdline") return cmd end,
  fileInfo = function(path)
    assert(path == "/home/test/.local/state/astral/travel-" .. uuid)
    if present then return {} end
  end,
  setUpdateInterval = function(ms) assert(ms == 3000) end,
}
ui = { glyph = function(spec) return spec end }
barWidget = {
  render = function(spec) icon = spec end,
  setTooltip = function(text) tooltip = text end,
  setVisible = function(value) visible = value end,
}
local source = "desktop/noctalia/astral/travel.luau"
dofile(source)
update()
assert(visible == false)
present = true
update()
assert(visible and icon.name == "plane" and tooltip:match("Travel Mode"))
present = false
onResume()
assert(visible == false)
present = true
cmd = cmd .. " rd.luks.name=00000000-2222-3333-4444-555555555555=other"
dofile(source)
update()
assert(visible == false)
