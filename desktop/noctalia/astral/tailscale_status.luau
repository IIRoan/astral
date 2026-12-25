-- Share only what the bar shows. The full status lists every device.
return function(status)
  local shared = { tip = "Unavailable" }
  if status then
    shared.running = status.BackendState == "Running"
    shared.tip = status.BackendState
  end
  if shared.running then
    shared.tip = (status.TailscaleIPs or {})[1] or "Connected"
    local node = "Exit node off"
    local active = status.ExitNodeStatus
    if active then
      shared.exitNode = active.Online and "online" or "offline"
      node = (active.TailscaleIPs or {})[1] or "Exit node"
      for _, peer in pairs(status.Peer or {}) do
        if peer.ID == active.ID then node = peer.HostName end
      end
      if not active.Online then node = node .. " · Offline" end
    end
    shared.tip = shared.tip .. "\n" .. node
  end
  noctalia.state.set("tailscale", shared)
end
