local publish = require("./tailscale_status.luau")
local outer, width = 404, 380
local status, prefs, devices
local generation = 0
local home, load, settings, accounts

local function label(text, heading)
  return ui.label({ text = text, maxLines = 1, fontSize = heading and 16 or 13,
    fontWeight = heading and "bold" or "normal",
    color = heading and "primary" or "on_surface_variant" })
end

local function button(text, click, selected, glyph, size)
  return ui.button({ text = text, onClick = click, selected = selected or false, glyph = glyph,
    variant = "ghost", width = size or width, height = 32, fontSize = 13, contentAlign = "start" })
end

local function space()
  return ui.box({ flexGrow = 1, height = 1 })
end

local function show(title, rows, back, action)
  local header = { label(title, true), space() }
  if back then action = button("Back", back, false, "chevron-left", 82) end
  if action then
    table.insert(header, action)
    table.insert(header, ui.box({ width = 4, height = 1 }))
  end
  table.insert(header, ui.button({ glyph = "x", variant = "outline", width = 32, height = 32,
    glyphSize = 14, tooltip = "Close", onClick = function() panel.close() end }))
  if #rows > 11 then
    rows = { ui.scroll({ width = width, height = 398, gap = 4, padding = 0 }, rows) }
  end
  panel.render(ui.column({ gap = 12, width = outer }, {
    ui.row({ width = outer, height = 32, align = "center", gap = 4 }, header),
    ui.column({ width = outer, gap = 6, padding = 12, radius = 12,
      fill = "surface_container", border = "outline_variant", borderWidth = 1 }, rows),
  }))
end

-- Polkit can take focus and dismiss the dropdown. Resume the completed
-- request once on reopen, without running the privileged command twice.
local resume
local function run(args, authorize, done)
  local token = generation
  local function deliver(result)
    if not result or result.exitCode ~= 0 then
      local reason = result and result.stderr or ""
      if authorize and reason:find("Access denied", 1, true) then
        local elevated = { "pkexec", "/usr/bin/tailscale" }
        for i = 2, #args do table.insert(elevated, args[i]) end
        run(elevated, false, done)
        return
      end
      if reason:find("failed to connect to local tailscaled", 1, true) then
        show("Tailscale", { label("Tailscale is turned off"), button("Turn on Tailscale", function()
          show("Tailscale", { label("Turning on…") })
          run({ "pkexec", "/usr/bin/systemctl", "enable", "--now", "tailscaled.service" }, false,
            function() load(home) end)
        end, false, "power") })
        return
      end
      show("Tailscale", { label(reason:match("[^\n]+") or "Command failed"),
        button("Try again", function() load(home) end) })
      return
    end
    done(result.stdout, result.stderr)
  end
  local function finish(result)
    if token == generation then
      deliver(result)
    elseif args[1] == "pkexec" and generation == token + 1 and not (result and result.exitCode == 126) then
      resume = function() deliver(result) end
      if not noctalia.runAsync({ "noctalia", "msg", "panel-open", "iiroan/astral:tailscale" }) then
        resume = nil
        noctalia.notifyError("Tailscale", "Could not reopen the panel.")
      end
    end
  end
  -- Noctalia stops commands after five seconds by default. Changes can wait
  -- for a password or the network, so allow them its maximum of one minute.
  local timeout = (authorize or args[1] == "pkexec") and 60000 or nil
  if not noctalia.runAsync(args, finish, timeout) then finish(nil) end
end

local function change(args, nextPage)
  show("Tailscale", { label("Applying changes…") })
  run(args, true, function() load(nextPage or home) end)
end

local function confirm(title, action, back)
  show("Confirm change", { label(title), button("Apply", action, true), button("Cancel", back) })
end

local function launch(args)
  panel.close()
  if not noctalia.runAsync(args) then noctalia.notifyError("Tailscale", "Could not start " .. args[1]) end
end

local function terminal(...)
  launch({ "foot", "--hold", "-T", "Tailscale", "tailscale", ... })
end

-- Signing in needs an administrator and prints a link to open.
local function signIn(command)
  launch({ "foot", "--hold", "-T", "Tailscale", "pkexec", "/usr/bin/tailscale", command })
end

local function copy(value)
  return button(value, function() launch({ "wl-copy", "--", value }) end, false, "copy")
end

local function exitButton(peer)
  local ip = (peer.TailscaleIPs or {})[1]
  local selected = status.ExitNodeStatus and status.ExitNodeStatus.ID == peer.ID
  if not peer.Online or not ip then return label(peer.HostName .. (selected and " · Selected · Offline" or " · Offline")) end
  return button(peer.HostName, function()
    change({ "tailscale", "set", "--exit-node=" .. ip })
  end, selected, "arrows-exchange")
end

local function peers()
  local rows = {}
  for _, peer in ipairs(devices) do
    local ip = (peer.TailscaleIPs or {})[1]
    local name = peer.HostName
    table.insert(rows, button(name .. (peer.Online and " · Online" or " · Offline"), function()
      local detail = { label((peer.OS or "Device") .. (peer.Active and (peer.CurAddr ~= "" and " · Direct" or " · Relay") or "")) }
      for _, address in ipairs(peer.TailscaleIPs or {}) do table.insert(detail, copy(address)) end
      if peer.DNSName and peer.DNSName ~= "" then table.insert(detail, copy(peer.DNSName)) end
      if peer.ExitNodeOption then
        table.insert(detail, label("EXIT NODE"))
        table.insert(detail, exitButton(peer))
      end
      if ip then
        table.insert(detail, button("Ping", function() terminal("ping", "--c=4", ip) end))
        table.insert(detail, button("SSH", function() terminal("ssh", ip) end))
        table.insert(detail, button("Send files…", function()
          launch({ "foot", "--hold", "python3", "-IS", noctalia.pluginDir() .. "/tailscale_tool.py", "send", ip })
        end))
      end
      show(name, detail, peers)
    end, false, "chevron-right"))
  end
  if #rows == 0 then rows[1] = label("No other devices") end
  show("Devices", rows, home)
end

local function toggle(key, title, back, immediate)
  local enabled = prefs[key]
  return button(title .. (enabled and " · On" or " · Off"), function()
    local function apply()
      change({ "tailscale", "set", "--" .. key .. "=" .. tostring(not enabled) }, back)
    end
    if immediate then apply() else confirm((enabled and "Disable " or "Enable ") .. title .. "?", apply, back) end
  end, enabled)
end

local names = {
  ["accept-dns"] = "Use Tailscale DNS", ["accept-routes"] = "Accept subnet routes",
  ["shields-up"] = "Block incoming connections", ["ssh"] = "Tailscale SSH",
  ["exit-node-allow-lan-access"] = "Allow local network access",
  ["advertise-exit-node"] = "Offer this device as an exit node",
  ["webclient"] = "Web interface", ["snat-subnet-routes"] = "SNAT subnet routes",
}
settings = function()
  local keys, rows = {}, {}
  for key in pairs(prefs) do
    if key ~= "exit-node" then table.insert(keys, key) end
  end
  table.sort(keys)
  for _, key in ipairs(keys) do
    local title = names[key] or key:gsub("-", " "):gsub("^%l", string.upper)
    if type(prefs[key]) == "boolean" then
      table.insert(rows, toggle(key, title, settings))
    else
      table.insert(rows, button(title .. " · " .. (prefs[key] ~= "" and tostring(prefs[key]) or "Default"), function()
        launch({ "foot", "--hold", "python3", "-IS", noctalia.pluginDir() .. "/tailscale_tool.py", "set", key })
      end))
    end
  end
  if #rows == 0 then rows[1] = label("Preferences unavailable") end
  show("Preferences", rows, home)
end

local function profiles()
  show("Accounts", { label("Loading profiles…") })
  run({ "tailscale", "switch", "--list", "--json" }, true, function(output)
    local rows = {}
    for _, profile in ipairs(noctalia.json.decode(output) or {}) do
      local name = profile.nickname or profile.account or profile.tailnet or profile.id
      table.insert(rows, button(name, function()
        if not profile.selected then change({ "tailscale", "switch", profile.id }) end
      end, profile.selected))
    end
    if #rows == 0 then rows[1] = label("No saved accounts") end
    show("Switch account", rows, accounts)
  end)
end

accounts = function()
  local userID = (status.Self or {}).UserID
  local user = (status.User or {})[tostring(userID)] or {}
  local rows = {
    label(user.LoginName or (status.CurrentTailnet or {}).Name or "No active account"),
    button("Switch account…", profiles, false, "arrows-exchange"),
    button("Add account…", function() signIn("login") end),
    button("Log out", function()
      confirm("Expire this device’s login?", function() change({ "tailscale", "logout" }) end, accounts)
    end),
  }
  show("Accounts", rows, home)
end

local tools
local function commands()
  run({ "tailscale", "--help" }, false, function(out, err)
    local rows = {}
    local help = (out or "") .. (err or "")
    local section = help:match("SUBCOMMANDS(.-)FLAGS") or ""
    for name in section:gmatch("\n  ([%w%-]+) +") do
      table.insert(rows, button(name .. "…", function()
        launch({ "foot", "--hold", "python3", "-IS", noctalia.pluginDir() .. "/tailscale_tool.py", "cli", name })
      end))
    end
    if #rows == 0 then rows[1] = button("Command help", function() terminal("--help") end) end
    show("Tailscale commands", rows, tools)
  end)
end

tools = function()
  local rows = {
    button("Admin console", function() launch({ "xdg-open", "https://login.tailscale.com/admin" }) end),
    button("Receive files…", function()
      launch({ "foot", "--hold", "python3", "-IS", noctalia.pluginDir() .. "/tailscale_tool.py", "receive" })
    end),
    button("Network check", function() terminal("netcheck") end),
    button("DNS status", function() terminal("dns", "status") end),
    button("Serve status", function() terminal("serve", "status") end),
    button("Funnel status", function() terminal("funnel", "status") end),
    button("Version", function() terminal("version") end),
    button("All Tailscale commands", commands, false, "chevron-right"),
  }
  show("Tools", rows, home)
end

home = function()
  local running = status.BackendState == "Running"
  local ip = (status.TailscaleIPs or {})[1]
  local tailnet = (status.CurrentTailnet or {}).Name
  local rows = {
    ui.row({ width = width, align = "center", gap = 6 }, {
      label((status.Self or {}).HostName or "This device", true), space(),
      ui.box({ width = 7, height = 7, radius = 4, fill = running and "primary" or "outline" }),
      label(running and "Connected" or status.BackendState),
    }),
  }
  if tailnet then table.insert(rows, label(tailnet)) end
  if ip then table.insert(rows, copy(ip)) end
  if running then
    table.insert(rows, ui.separator({ width = width, height = 10 }))
    table.insert(rows, label("Exit node"))
    table.insert(rows, button("Direct internet", function()
      change({ "tailscale", "set", "--exit-node=" })
    end, not status.ExitNodeStatus, "world"))
    for _, peer in ipairs(devices) do
      if peer.ExitNodeOption then table.insert(rows, exitButton(peer)) end
    end
    if prefs["exit-node-allow-lan-access"] ~= nil then
      table.insert(rows, toggle("exit-node-allow-lan-access", names["exit-node-allow-lan-access"], home, true))
    end
  end
  table.insert(rows, ui.separator({ width = width, height = 10 }))
  local half = (width - 6) / 2
  table.insert(rows, ui.row({ gap = 6 }, {
    button("Devices · " .. #devices, peers, false, "layout-grid", half),
    button("Accounts", accounts, false, "user", half),
  }))
  table.insert(rows, ui.row({ gap = 6 }, {
    button("Preferences", settings, false, "settings", half),
    button("Tools", tools, false, "adjustments-horizontal", half),
  }))
  local function connectionAction()
    if running then confirm("Disconnect from Tailscale?", function() change({ "tailscale", "down" }) end, home)
    elseif status.BackendState == "Stopped" then change({ "tailscale", "up" })
    else signIn("up") end
  end
  local action = ui.button({
    text = running and "Disconnect" or "Connect", glyph = "power", glyphSize = 15,
    variant = "outline", width = 132, height = 32, fontSize = 13, onClick = connectionAction,
    tooltip = running and "Disconnect this device from Tailscale" or "Connect this device to Tailscale",
  })
  show("Tailscale", rows, nil, action)
end

load = function(page)
  run({ "tailscale", "status", "--json" }, false, function(output)
    status = noctalia.json.decode(output)
    publish(status)
    devices = {}
    for _, peer in pairs(status.Peer or {}) do table.insert(devices, peer) end
    table.sort(devices, function(a, b) return a.HostName < b.HostName end)
    local token = generation
    local function finish(result)
      if token ~= generation then return end
      prefs = result and result.exitCode == 0 and noctalia.json.decode(result.stdout) or {}
      page()
    end
    if not noctalia.runAsync({ "tailscale", "get", "--json" }, finish) then finish(nil) end
  end)
end

function onOpen()
  generation = generation + 1
  if resume then
    local deliver = resume
    resume = nil
    deliver()
    return
  end
  show("Tailscale", { label("Loading…") })
  load(home)
end

function onClose() generation = generation + 1 end
