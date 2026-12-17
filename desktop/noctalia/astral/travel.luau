-- Only a verified removal by Travel Mode creates this per-volume hint.
local state = noctalia.getenv("XDG_STATE_HOME")
if not state or state == "" then state = noctalia.getenv("HOME") .. "/.local/state" end
local uuid
for arg in (noctalia.readFile("/proc/cmdline") or ""):gmatch("%S+") do
  local id = arg:match("^rd%.luks%.uuid=([^=]+)") or arg:match("^rd%.luks%.name=([^=]+)")
  if id then
    id = id:gsub("^luks%-", "")
    if #id ~= 36 or not id:match("^[%x%-]+$") or (uuid and uuid ~= id) then
      uuid = nil
      break
    end
    uuid = id
  end
end

function update()
  if not uuid or not noctalia.fileInfo(state .. "/astral/travel-" .. uuid) then
    barWidget.setVisible(false)
    return
  end
  barWidget.render(ui.glyph({ name = "plane", size = 19, color = "primary" }))
  barWidget.setTooltip("Travel Mode · Last verified on\nReview in the launcher before travel. Fully shut down.")
  barWidget.setVisible(true)
end

function onResume() update() end
noctalia.setUpdateInterval(3000)
