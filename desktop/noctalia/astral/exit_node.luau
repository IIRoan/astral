local busy, target, previous

local function show(icon, color, tooltip, value)
  target = value
  barWidget.render(ui.glyph({ name = icon, size = 19, color = color }))
  barWidget.setTooltip(tooltip)
  barWidget.setVisible(true)
end

local function render(status)
  if not status or status.BackendState ~= "Running" then
    target = nil
    barWidget.setVisible(false)
    return
  end

  local active = status.ExitNodeStatus
  local selected, candidate
  local count = 0
  for _, peer in pairs(status.Peer or {}) do
    if active and active.ID == peer.ID then selected = peer end
    if peer.ExitNodeOption then
      count = count + 1
      if count == 1 or previous == peer.ID then candidate = peer end
    end
  end

  local ip = (status.TailscaleIPs or {})[1]
  local info = "Tailscale" .. (ip and " · " .. ip or "") .. "\n"
  if active then
    previous = active.ID
    local name = selected and selected.HostName or (active.TailscaleIPs or {})[1] or "Unknown"
    local online = active.Online
    show(online and "arrows-exchange" or "alert-triangle", online and "primary" or "error",
      info .. "Exit node · " .. name .. (online and " · Online" or " · Offline") ..
      "\nClick to stop using the exit node", "")
  elseif candidate and (count == 1 or previous == candidate.ID) then
    local address = (candidate.TailscaleIPs or {})[1]
    local available = candidate.Online and address
    show("world", "on_surface_variant", info .. "Exit node off\n" ..
      (available and "Click to use " or "Offline · ") .. candidate.HostName, available)
  else
    show("world", "on_surface_variant", info .. "Exit node off\n" ..
      (count == 0 and "No exit nodes available" or "Select an exit node in Tailscale first"))
  end
end

function update()
  if busy then return end
  busy = true
  if not noctalia.runAsync({ "tailscale", "status", "--json" }, function(result)
    busy = false
    render(result.exitCode == 0 and noctalia.json.decode(result.stdout))
  end) then
    busy = false
    render(nil)
  end
end

local function finish(result)
  busy = false
  if not result or result.exitCode ~= 0 then
    noctalia.notifyError("Tailscale", "Could not change the exit node. Check Tailscale status and permissions.")
  end
  update()
end

function onClick()
  if busy or not target then return end
  busy = true
  local option = "--exit-node=" .. target
  barWidget.setTooltip("Tailscale · Changing exit node…")
  if not noctalia.runAsync({ "tailscale", "set", option }, function(result)
    if result.exitCode ~= 0 and (result.stderr or ""):find("Access denied", 1, true) then
      if not noctalia.runAsync({ "pkexec", "/usr/bin/tailscale", "set", option }, finish) then finish(nil) end
    else
      finish(result)
    end
  end) then finish(nil) end
end

function onResume() update() end
noctalia.setUpdateInterval(5000)
