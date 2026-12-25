-- Run by test_astral_luau.py. Each script gets its own environment and shell replies.
local sources = require("./sources")
local checks = {}

local function node(spec, children)
  spec.children = children or {}
  return spec
end

local function fields(base, more)
  for key, value in more or {} do base[key] = value end
  return base
end

-- Load a script like Noctalia does, with only the given shell functions.
local function start(name, noctalia, globals)
  local env = setmetatable(fields({
    noctalia = noctalia,
    ui = setmetatable({}, { __index = function() return node end }),
  }, globals), { __index = getfenv() })
  local modules = {}
  function env.require(path)
    if modules[path] == nil then
      local chunk = assert(loadstring(sources[string.sub(path, 3)], path))
      modules[path] = setfenv(chunk, env)() or true
    end
    return modules[path]
  end
  env.require("./" .. name)
  return env
end

local function find(root, test)
  if test(root) then return root end
  for _, child in root.children or {} do
    local match = find(child, test)
    if match then return match end
  end
  return nil
end

local function key(root, name) return find(root, function(item) return item.key == name end) end
local function text(root, value) return find(root, function(item) return item.text == value end) end

local function equal(actual, expected)
  if actual ~= expected then error(`expected {expected}, got {actual}`, 2) end
end

function checks.focus()
  local event, bar, commands, state, toggled = nil, nil, {}, {}, nil
  local screen = { name = "DP-1", width = 1920 }
  local focus = start("focus.luau", {
    fileInfo = function() return nil end, pluginDir = function() return "/plugin" end,
    outputs = function() return { { name = "eDP-1", width = 1280 }, screen } end,
    runAsync = function(args) table.insert(commands, table.concat(args, " ")) return true end,
    state = { set = function(name, value) state[name] = value end },
    togglePanel = function(name) toggled = name end,
    compositor = { subscribe = function(_, callback) event = callback end },
  }, { barWidget = {
    outputName = function() return "DP-1" end, render = function(root) bar = root end,
  } })
  -- Nothing is known about the desktop yet.
  assert(text(bar, "Desktop") and text(bar, "Search"))
  focus.onScroll("vertical", 1, true)
  equal(#commands, 0)

  event("WorkspacesChanged", { workspaces = {
    { id = 12, idx = 2, output = "DP-1", active_window_id = 5 },
    { id = 11, idx = 1, output = "DP-1", is_active = true, active_window_id = 3 },
    { id = 21, idx = 3, output = "eDP-1", is_active = true },
  } })
  event("WindowsChanged", { windows = {
    { id = 4, workspace_id = 11, app_id = "foot", title = "foot", layout = { pos_in_scrolling_layout = { 2, 1 } } },
    { id = 3, workspace_id = 11, app_id = "firefox", title = "News - Firefox", layout = { pos_in_scrolling_layout = { 1, 1 } } },
    { id = 6, workspace_id = 11, app_id = "org.example.Notes", title = "a\nb" },
    { id = 5, workspace_id = 12, app_id = "firefox", title = "Other" },
  } })
  assert(key(bar, "workspace-11") and key(bar, "workspace-12") and not key(bar, "workspace-21"))
  equal(key(bar, "workspace-11").fill, "hover")
  assert(text(bar, "Firefox") and text(bar, "News"))

  -- Windows follow the columns on screen, with floating windows last.
  key(bar, "app").onClick()
  equal(toggled, "iiroan/astral:windows")
  equal(state.focusMenu.number, 1)
  equal(state.focusMenu.window, 3)
  local names = {}
  for _, item in state.focusMenu.items do table.insert(names, item.id .. item.name) end
  equal(table.concat(names, ","), "3News,4Terminal,6a b")

  focus.onScroll("vertical", 1, true)
  equal(commands[#commands], "niri msg action focus-window --id 4")
  focus.onScroll("vertical", -1, true)
  equal(commands[#commands], "niri msg action focus-window --id 6")
  focus.onScroll("vertical", 1, false)
  equal(#commands, 2)
  focus.onHover("true", "workspace-11")
  focus.onScroll("vertical", -1, true)
  equal(commands[#commands], "python3 -IS /plugin/niri.py focus 12")
  focus.onHover("false", "workspace-11")

  event("WorkspaceActivated", { id = 12 })
  assert(text(bar, "Other"))
  event("WindowClosed", { id = 5 })
  assert(text(bar, "Desktop"))
  event("reset")
  assert(not key(bar, "workspace-11"))

  -- A narrow display drops the app name before the window title.
  screen.width = 1280
  event("WorkspacesChanged", { workspaces = {
    { id = 11, idx = 1, output = "DP-1", is_active = true, active_window_id = 3 } } })
  event("WindowsChanged", { windows = { { id = 3, workspace_id = 11, app_id = "firefox", title = "News" } } })
  assert(text(bar, "News") and not text(bar, "Firefox"))
end

function checks.windows()
  local shown, closed, command
  local context = { number = 2, window = 9, items = {} }
  for i = 1, 7 do context.items[i] = { id = i, name = "Window " .. i, glyph = "world", active = i == 2 } end
  local menu = start("windows.luau", {
    pluginDir = function() return "/plugin" end,
    runAsync = function(args) command = table.concat(args, " ") return true end,
    state = { get = function(name) equal(name, "focusMenu") return context end },
  }, { panel = {
    render = function(root) shown, closed = root, false end, close = function() closed = true end,
  } })
  menu.onOpen()
  assert(text(shown, "Workspace 2") and text(shown, "Window 2").selected)
  assert(not find(shown, function(item) return item.height == 252 end))
  text(shown, "Window 7").onClick()
  assert(closed)
  equal(command, "niri msg action focus-window --id 7")

  text(shown, "Column actions").onClick()
  text(shown, "Move column left").onClick()
  equal(command, "python3 -IS /plugin/niri.py left 9")
  text(shown, "Close window").onClick()
  equal(command, "niri msg action close-window --id 9")
  text(shown, "Back to windows").onClick()
  text(shown, "Send active window to…").onClick()
  equal(command, "noctalia msg panel-open launcher /send")

  -- A longer list scrolls, and an empty workspace has no window actions.
  context.items[8] = { id = 8, name = "Window 8", glyph = "world" }
  menu.onOpen()
  assert(find(shown, function(item) return item.height == 252 end))
  context = nil
  menu.onOpen()
  assert(text(shown, "Windows") and text(shown, "All windows"))
  assert(not text(shown, "Column actions") and not text(shown, "Send active window to…"))
end

function checks.provider()
  local now, socket, callback, command, shown, failure = 1000, nil, nil, nil, nil, nil
  local noctalia = {
    pluginDir = function() return "/plugin" end, nowMs = function() return now end,
    getenv = function(name) equal(name, "NIRI_SOCKET") return socket end,
    json = { decode = function(value) return value end },
    fuzzyScore = function(query, value) return if string.find(value, query, 1, true) then 5 else nil end,
    notifyError = function(_, message) failure = message end,
    runAsync = function(args, reply)
      command, callback = table.concat(args, " "), reply
      return true
    end,
  }
  local launcher = { setResults = function(query, rows) shown = { query = query, rows = rows } end }
  local function reply(data, code) callback({ exitCode = code or 0, stdout = data }) end
  local send = start("send.luau", noctalia, { launcher = launcher })

  send.onQuery("")
  equal(shown.rows[1].id, "hint")
  equal(command, nil)

  -- Fast typing sends one request and answers only the latest text.
  socket = "/run/niri"
  send.onQuery("H")
  equal(command, "python3 -IS /plugin/niri.py send")
  command = nil
  send.onQuery("HDMI")
  equal(command, nil)
  local rows = {
    { id = "7", number = "1", title = "Workspace 1", search = "1 DP-1" },
    { id = "8", number = "2", title = "Workspace 2", search = "2 HDMI-A-1" },
  }
  reply({ rows = rows })
  equal(shown.query, "HDMI")
  equal(#shown.rows, 1)
  equal(shown.rows[1].id, "8")

  -- "1" means workspace 1, not the display HDMI-A-1. The snapshot is still fresh.
  send.onQuery("1")
  equal(command, nil)
  equal(#shown.rows, 1)
  equal(shown.rows[1].id, "7")
  now += 750
  send.onQuery("")
  reply({ rows = {} })
  equal(shown.rows[1].title, "No other workspace available")
  now += 750
  send.onQuery("")
  reply({ error = "No active window" })
  equal(shown.rows[1].title, "No active window")
  send.onQuery("")
  reply(nil, 1)
  equal(shown.rows[1].title, "Could not read Niri workspaces")

  command = nil
  send.onActivate("hint")
  equal(command, nil)
  send.onActivate("8")
  equal(command, "python3 -IS /plugin/niri.py send 8")
  reply({ ok = true })
  equal(failure, nil)
  send.onActivate("8")
  reply({ error = "The window has moved" })
  equal(failure, "The window has moved")
end

function checks.power()
  local shown, watch, state, reads, closed = nil, nil, {}, {}, false
  local power = start("power_panel.luau", {
    formatTime = function(_, at) return "t" .. at end,
    readFileAsync = function(path, reply) reads[path] = reply end,
    state = {
      set = function(name, value) state[name] = value end,
      watch = function(name, callback) equal(name, "powerHistory") watch = callback end,
    },
  }, { panel = { render = function(root) shown = root end, close = function() closed = true end } })
  watch({ { at = 1, watts = 5 } })
  equal(shown, nil)
  power.onOpen()
  assert(state.powerVisible and text(shown, "Waiting for CPU power data"))

  watch({ { at = 100, watts = 40 }, { at = 200, watts = 10 }, { at = 202, watts = 20 } })
  -- One minute leaves out the reading from 102 seconds ago.
  assert(text(shown, "20.0 W") and text(shown, "15.0 W") and text(shown, "0–20 W"))
  assert(text(shown, "t200 – t202") and text(shown, "1 min").selected)
  local limit = "/sys/class/powercap/intel-rapl:0/constraint_%d_power_limit_uw"
  reads[string.format(limit, 0)]("28000000\n")
  reads[string.format(limit, 1)](nil)
  assert(text(shown, "28.0 W") and text(shown, "—"))
  power.onGraphMove("0")
  assert(text(shown, "t200  10.0 W"))
  power.onGraphLeave()
  assert(text(shown, "t200 – t202"))
  text(shown, "5 min").onClick()
  assert(text(shown, "40.0 W") and text(shown, "t100 – t202"))

  find(shown, function(item) return item.tooltip == "Close" end).onClick()
  assert(closed)
  power.onClose()
  equal(state.powerVisible, false)
  shown = nil
  watch({ { at = 300, watts = 5 } })
  reads[string.format(limit, 0)]("1")
  equal(shown, nil)
end

local name = ...
assert(checks[name], "Unknown check")()
