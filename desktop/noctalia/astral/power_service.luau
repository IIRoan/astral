-- Share one reading between all bars. Only send the full trace to an open panel.
local history = require("./power_history.luau")
-- Image instances follow user@UID.service. Earlier manual installs used the login name.
local uid = string.match(noctalia.getenv("XDG_RUNTIME_DIR") or "", "^/run/user/(%d+)$")
local path = uid and ("/run/astral-cpu-power-" .. uid .. "/watts")
local manualPath = "/run/astral-cpu-power-" .. (noctalia.getenv("USER") or "") .. "/watts"
local points = {}
local visible = false

local function publish()
  local point = points[#points]
  noctalia.state.set("powerLatest", point or {})
  if visible then noctalia.state.set("powerHistory", points) end
end

function update()
  local source = path or manualPath
  local info = noctalia.fileInfo(source)
  if not info and source ~= manualPath then
    source = manualPath
    info = noctalia.fileInfo(source)
  end
  local stamp = info and info.mtime
  local now = os.time()
  local last = points[#points]
  if not info and not last then return end
  if last and last.at == stamp and math.abs(now - stamp) <= 6 then return end
  local watts = info and tonumber(noctalia.readFile(source) or "")
  if history.append(points, now, stamp, watts) then publish() end
end

function onResume()
  points = {}
  publish()
  update()
end

noctalia.state.watch("powerVisible", function(open)
  visible = open
  if open then noctalia.state.set("powerHistory", points) end
end)
-- The existing sampler writes atomically every two seconds, independently of our timer.
noctalia.setUpdateInterval(1000)
