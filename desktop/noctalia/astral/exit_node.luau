-- Tailscale's nine-dot mark, with the four solid dots in the theme accent
-- when internet traffic goes through an exit node.
local function logo(connected, active)
  local color = "on_surface"
  if active then color = active.Online and "primary" or "error" end
  local rows = {}
  for y = 1, 3 do
    local dots = {}
    for x = 1, 3 do
      local solid = y == 2 or (y == 3 and x == 2)
      dots[x] = ui.box({ width = 5, height = 5, radius = 2.5, fill = color,
        opacity = solid and (connected and 1 or 0.45) or 0.2 })
    end
    rows[y] = ui.row({ gap = 2 }, dots)
  end
  return ui.column({ gap = 2 }, rows)
end

local busy = false
local function render(status)
  busy = false
  local running = status and status.BackendState == "Running"
  local active = status and status.ExitNodeStatus
  local tip = status and status.BackendState or "Unavailable"
  if running then
    tip = (status.TailscaleIPs or {})[1] or "Connected"
    local node = "Exit node off"
    if active then
      node = (active.TailscaleIPs or {})[1] or "Exit node"
      for _, peer in pairs(status.Peer or {}) do
        if peer.ID == active.ID then node = peer.HostName end
      end
      if not active.Online then node = node .. " · Offline" end
    end
    tip = tip .. "\n" .. node
  end
  barWidget.render(logo(running, active))
  barWidget.setTooltip("Tailscale · " .. tip)
  barWidget.setVisible(true)
end

function update()
  if busy then return end
  busy = true
  if not noctalia.runAsync({ "tailscale", "status", "--json" }, function(result)
    render(result.exitCode == 0 and noctalia.json.decode(result.stdout))
  end) then render(nil) end
end

function onResume() update() end
noctalia.setUpdateInterval(5000)
