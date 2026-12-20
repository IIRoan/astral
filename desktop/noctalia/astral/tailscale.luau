local width = 340
local status, prefs, devices
local generation = 0
local home, load, settings, accounts

local function label(text, heading)
  return ui.label({ text = text, maxLines = 1, fontSize = heading and 16 or 13,
    fontWeight = heading and "semibold" or "normal",
    color = heading and "on_surface" or "on_surface_variant" })
end

local function button(text, click, selected, glyph)
  return ui.button({ text = text, onClick = click, selected = selected or false, glyph = glyph,
    variant = "ghost", width = width, height = 34, contentAlign = "start" })
end

local function show(title, rows, back)
  local header = { label(title, true), ui.box({ flexGrow = 1, height = 1 }),
    ui.button({ glyph = "x", width = 32, height = 32, variant = "ghost", tooltip = "Close", onClick = function() panel.close() end }) }
  local body = { ui.row({ width = width, align = "center" }, header) }
  if back then table.insert(body, button("Back", back, false, "chevron-left")) end
  if #rows > 11 then
    table.insert(body, ui.scroll({ width = width + 14, height = 398, gap = 3, padding = 0 }, rows))
  else
    for _, row in ipairs(rows) do table.insert(body, row) end
  end
  panel.render(ui.column({ gap = 4, align = "center" }, body))
end

-- Ignore replies from a closed or reopened panel. Only explicit user actions
-- can request authentication. Polling and opening the menu stay unprivileged.
local function run(args, authorize, done)
  local token = generation
  local function finish(result)
    if token ~= generation then return end
    if not result or result.exitCode ~= 0 then
      local reason = result and result.stderr or ""
      if authorize and reason:find("Access denied", 1, true) then
        local elevated = { "pkexec", "/usr/bin/tailscale" }
        for i = 2, #args do table.insert(elevated, args[i]) end
        run(elevated, false, done)
        return
      end
      show("Tailscale", { label(reason:match("[^\n]+") or "Command failed"),
        button("Try again", function() load(home) end) })
      return
    end
    done(result.stdout, result.stderr)
  end
  if not noctalia.runAsync(args, finish) then finish(nil) end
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

accounts = function()
  show("Accounts", { label("Loading profiles…") })
  run({ "tailscale", "switch", "--list", "--json" }, true, function(output)
    local rows = {}
    for _, profile in ipairs(noctalia.json.decode(output) or {}) do
      local name = profile.nickname or profile.account or profile.tailnet or profile.id
      table.insert(rows, button(name, function()
        if not profile.selected then change({ "tailscale", "switch", profile.id }) end
      end, profile.selected))
    end
    table.insert(rows, button("Add account…", function() terminal("login") end))
    table.insert(rows, button("Log out", function()
      confirm("Expire this device’s login?", function() change({ "tailscale", "logout" }) end, accounts)
    end))
    show("Accounts", rows, home)
  end)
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
  local rows = { label(((status.Self or {}).HostName or "This device") .. (tailnet and " · " .. tailnet or "")) }
  if ip then table.insert(rows, copy(ip)) end
  if running then
    table.insert(rows, label("EXIT NODE"))
    table.insert(rows, button("Direct internet", function()
      change({ "tailscale", "set", "--exit-node=" })
    end, not status.ExitNodeStatus, "world"))
    for _, peer in ipairs(devices) do
      if peer.ExitNodeOption then table.insert(rows, exitButton(peer)) end
    end
    if prefs["exit-node-allow-lan-access"] ~= nil then
      table.insert(rows, toggle("exit-node-allow-lan-access", names["exit-node-allow-lan-access"], home, true))
    end
    table.insert(rows, ui.separator({ width = width }))
  end
  table.insert(rows, button("Devices · " .. #devices, peers, false, "layout-grid"))
  table.insert(rows, button("Accounts", accounts, false, "user"))
  table.insert(rows, button("Preferences", settings, false, "settings"))
  table.insert(rows, button("Tools", tools, false, "adjustments-horizontal"))
  table.insert(rows, button(running and "Disconnect" or "Connect", function()
    if running then confirm("Disconnect from Tailscale?", function() change({ "tailscale", "down" }) end, home)
    elseif status.BackendState == "Stopped" then change({ "tailscale", "up" })
    else terminal("up") end
  end))
  show(running and "Tailscale · Connected" or "Tailscale · " .. status.BackendState, rows)
end

load = function(page)
  run({ "tailscale", "status", "--json" }, false, function(output)
    status = noctalia.json.decode(output)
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
  show("Tailscale", { label("Loading…") })
  load(home)
end

function onClose() generation = generation + 1 end
