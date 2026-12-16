-- Run with LuaJIT from the repository root.
local history = dofile("desktop/noctalia/astral/power_history.luau")
local points = {}
assert(not history.summary(points, 60))
assert(not history.append(points, 10, nil, nil))
assert(not history.append(points, 10, 10, -1))
assert(not history.append(points, 10, 10, 0/0))
assert(history.append(points, 10, 10, 0))
assert(history.summary(points, 60).scale == 5)
assert(not history.append(points, 11, 10, 9))
assert(#points == 1 and points[1].watts == 0)
for i = 1, 200 do
  assert(history.append(points, 10 + 2*i, 10 + 2*i, 201 - i))
end
assert(#points == 150)
local minute = history.summary(points, 60)
local full = history.summary(points, 300)
assert(#minute.samples == 30 and #full.samples == 150)
assert(minute.current == 1 and minute.average == 15.5 and minute.peak == 30)
assert(full.current == 1 and full.average == 75.5 and full.peak == 150)
assert(#minute.values == 34 and minute.values[4] == 1 and minute.values[34] == 1/30)
assert(history.sampleAt(minute, 0).watts == 30)
assert(history.sampleAt(minute, 10 / 31).watts == 20)
assert(history.sampleAt(minute, 1).watts == 1)
assert(history.append(points, 420, 420, 18.5) and #points == 1)
assert(history.append(points, 400, 400, 21.5) and #points == 1)
assert(history.append(points, 407, 400, 21.5) and #points == 0)
assert(history.append(points, 409, 409, 5))
assert(history.append(points, 411, nil, nil) and #points == 0)
assert(not history.append(points, 411, 411, 1000))
assert(history.append(points, 413, 413, 12.8))
local first = history.summary(points, 60)
assert(#first.values == 0 and first.scale == 15 and first.current == 12.8)
assert(history.append(points, 415, 415, 16))
local second = history.summary(points, 60)
assert(#second.values == 6 and second.values[4] == 12.8 / 20 and second.values[5] == 16 / 20)
assert(second.current == 16 and second.peak == 16 and second.average == 14.4)
assert(history.sampleAt(second, 0).at == 413 and history.sampleAt(second, 1).at == 415)
assert(history.append(points, 417, 417, 0))
local third = history.summary(points, 60)
assert(third.current == 0 and third.peak == 16 and third.scale == 20)
assert(history.sampleAt(third, 1).watts == 0)
print("Power history checks passed")

-- Image-managed instances use the UID. Older installations use the login name.
local available, latest
package.loaded["./power_history.luau"] = history
noctalia = {
  getenv = function(key) return ({USER = "alex", XDG_RUNTIME_DIR = "/run/user/1001"})[key] end,
  fileInfo = function(file)
    if file == available then return {mtime = os.time()} end
  end,
  readFile = function(file) assert(file == available) return "13.5\n" end,
  state = {
    watch = function() end,
    set = function(key, value) if key == "powerLatest" then latest = value end end,
  },
  setUpdateInterval = function() end,
}
dofile("desktop/noctalia/astral/power_service.luau")
for _, id in ipairs({"1001", "alex"}) do
  available = "/run/astral-cpu-power-" .. id .. "/watts"
  onResume()
  assert(latest.watts == 13.5)
end
available = nil
update()
assert(latest.watts == nil)
print("Power service checks passed")
