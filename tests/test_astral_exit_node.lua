local command, callback, limit, interval, icon, tip, buttons
local shared, watchers = {}, {}
noctalia = {
  setUpdateInterval = function(ms) interval = ms end,
  state = {
    get = function(key) return shared[key] end,
    set = function(key, value)
      shared[key] = value
      for _, watcher in ipairs(watchers[key] or {}) do watcher(value) end
    end,
    watch = function(key, watcher)
      watchers[key] = watchers[key] or {}
      table.insert(watchers[key], watcher)
    end,
  },
  json = { decode = function(value) return value end },
  runAsync = function(args, cb, timeout)
    assert(not callback)
    command, callback, limit = table.concat(args, " "), cb, timeout
    return true
  end,
  pluginDir = function() return "/plugin" end,
}
local function element(props, children)
  props.children = children
  return props
end
ui = { box = element, row = element, column = element, label = element,
  button = element, scroll = element, separator = element }
barWidget = {
  render = function(props) icon = props.children[2].children[1] end,
  setTooltip = function(value) tip = value end,
  setVisible = function(value) assert(value) end,
}
panel = {
  render = function(root)
    buttons = {}
    local function collect(item)
      if item.text and item.onClick then buttons[item.text] = item end
      for _, child in ipairs(item.children or {}) do collect(child) end
    end
    collect(root)
  end,
  close = function() onClose() end,
}

local function reply(expected, stdout, err, code)
  assert(command == expected, tostring(command))
  local cb = callback
  command, callback = nil, nil
  cb({ exitCode = code or 0, stdout = stdout, stderr = err })
end

local function click(name) assert(buttons[name], name).onClick() end
local peer = { ID = "a", ExitNodeOption = true, Online = true, HostName = "home", TailscaleIPs = {"100.64.0.2"} }
local status = { BackendState = "Running", TailscaleIPs = {"100.64.0.1"}, Peer = { a = peer } }
local read = "tailscale status --json"
local function loaded()
  reply(read, status)
  reply("tailscale get --json", { ["accept-dns"] = true, ["exit-node-allow-lan-access"] = false, hostname = "" })
end

local plugin = "desktop/noctalia/astral/"
package.loaded["./tailscale_status.luau"] = dofile(plugin .. "tailscale_status.luau")
-- Two bars share one check.
dofile(plugin .. "exit_node.luau")
dofile(plugin .. "exit_node.luau")
assert(not command and tip == "Tailscale · Unavailable")
dofile(plugin .. "tailscale_service.luau")
assert(interval == 15000)
update()
update()
reply(read, status)
assert(#watchers.tailscale == 2 and not callback)
assert(icon.fill == "on_surface" and tip:find("100.64.0.1", 1, true))
update()
reply(read, "", "not running", 1)
assert(interval == 60000 and tip == "Tailscale · Unavailable")
onResume()
reply(read, status)
assert(interval == 15000 and tip:find("Exit node off"))
dofile(plugin .. "tailscale.luau")
onOpen()
loaded()
assert(buttons["Direct internet"].selected)
assert(buttons.Disconnect.glyph == "power" and buttons.Disconnect.variant == "outline")
click("Disconnect")
assert(not command and buttons.Apply)
click("Cancel")
click("home")
assert(limit == 60000)
reply("tailscale set --exit-node=100.64.0.2", "", "Access denied", 1)
-- Typing a password takes longer than the default limit of five seconds.
assert(limit == 60000)
reply("pkexec /usr/bin/tailscale set --exit-node=100.64.0.2")
assert(not limit)
status.ExitNodeStatus = { ID = "a", Online = true }
loaded()
assert(buttons.home.selected)
-- The bar follows the panel without waiting for the next check.
assert(icon.fill == "primary" and tip:find("home"))
status.ExitNodeStatus.Online = false
peer.Online = false
onResume()
reply(read, status)
assert(icon.fill == "error" and tip:find("Offline"))
click("Direct internet")
reply("tailscale set --exit-node=")
status.ExitNodeStatus = nil
loaded()
assert(not buttons.home)
click("Preferences")
click("Use Tailscale DNS · On")
assert(not command)
click("Apply")
reply("tailscale set --accept-dns=false")
loaded()
click("Back")
click("Devices · 1")
assert(not command and buttons["home · Offline"])
click("Back")
click("Accounts")
assert(not command and buttons["Switch account…"])
click("Switch account…")
reply("tailscale switch --list --json", "", "Access denied", 1)
onClose()
reply("pkexec /usr/bin/tailscale switch --list --json", {{id = "abc", account = "Work"}})
assert(command == "noctalia msg panel-open iiroan/astral:tailscale")
command = nil
onOpen()
assert(not command and buttons.Work)
click("Work")
reply("tailscale switch abc")
loaded()
click("Accounts")
click("Switch account…")
reply("tailscale switch --list --json", "", "Access denied", 1)
onClose()
reply("pkexec /usr/bin/tailscale switch --list --json", "", "Cancelled", 126)
assert(not command)
onOpen()
loaded()
click("Tools")
assert(not command)
click("All Tailscale commands")
reply("tailscale --help", "", "SUBCOMMANDS\n  ping   Ping\n  dns  DNS\nFLAGS")
click("ping…")
assert(command == "foot --hold python3 -IS /plugin/tailscale_tool.py cli ping")
onOpen()
onClose()
reply(read, status)
assert(not command)
onOpen()
reply(read, "", "failed to connect to local tailscaled; it doesn't appear to be running", 1)
click("Turn on Tailscale")
assert(limit == 60000)
reply("pkexec /usr/bin/systemctl enable --now tailscaled.service")
status.BackendState = "NeedsLogin"
loaded()
click("Connect")
assert(command == "foot --hold -T Tailscale pkexec /usr/bin/tailscale up")
status.BackendState = "Stopped"
onOpen()
loaded()
assert(buttons.Connect and not buttons.home)
