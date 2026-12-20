local command, callback, icon, tip, visible, failure
noctalia = {
  setUpdateInterval = function(ms) assert(ms == 5000) end,
  json = { decode = function(value) return value end },
  runAsync = function(args, cb)
    assert(not callback)
    command, callback = table.concat(args, " "), cb
    return true
  end,
  notifyError = function() failure = true end,
}
ui = { glyph = function(props) return props end }
barWidget = {
  render = function(props) icon = props.name end,
  setTooltip = function(value) tip = value end,
  setVisible = function(value) visible = value end,
}
dofile("desktop/noctalia/astral/exit_node.luau")

local function reply(expected, stdout, err)
  assert(command == expected, command)
  local cb = callback
  command, callback = nil, nil
  cb({ exitCode = err and 1 or 0, stdout = stdout, stderr = err })
end

local peer = { ID = "a", ExitNodeOption = true, Online = true, HostName = "home", TailscaleIPs = {"100.64.0.2"} }
local status = { BackendState = "Running", TailscaleIPs = {"100.64.0.1"}, Peer = { a = peer } }
local read = "tailscale status --json"
update()
reply(read, status)
assert(visible and icon == "world" and tip:find("home") and tip:find("100.64.0.1", 1, true))
onClick()
onClick()
update()
reply("tailscale set --exit-node=100.64.0.2")
status.ExitNodeStatus = { ID = "a", Online = true }
reply(read, status)
assert(icon == "arrows-exchange" and tip:find("Online"))
status.ExitNodeStatus.Online = false
onResume()
reply(read, status)
assert(icon == "alert-triangle" and tip:find("Offline"))
onClick()
reply("tailscale set --exit-node=", nil, "Access denied")
reply("pkexec /usr/bin/tailscale set --exit-node=")
status.ExitNodeStatus = nil
status.Peer.b = { ID = "b", ExitNodeOption = true, Online = true }
reply(read, status)
onClick()
reply("tailscale set --exit-node=100.64.0.2", nil, "failed")
assert(failure)
peer.Online = false
reply(read, status)
onClick()
assert(not callback)
dofile("desktop/noctalia/astral/exit_node.luau")
update()
reply(read, status)
onClick()
assert(not callback and tip:find("Select"))
update()
reply(read, { BackendState = "Stopped" })
assert(not visible)
