-- Tailscale's nine-dot mark, with the four solid dots in the theme accent
-- when internet traffic goes through an exit node.
local function logo(connected, exitNode)
  local color = "on_surface"
  if exitNode then color = exitNode == "online" and "primary" or "error" end
  local rows = {}
  for y = 1, 3 do
    local dots = {}
    for x = 1, 3 do
      local solid = y == 2 or (y == 3 and x == 2)
      dots[x] = ui.box({ width = 3, height = 3, radius = 1.5, fill = color,
        opacity = solid and (connected and 1 or 0.45) or 0.2 })
    end
    rows[y] = ui.row({ gap = 2 }, dots)
  end
  return ui.column({ gap = 2 }, rows)
end

local function render(status)
  status = status or { tip = "Unavailable" }
  barWidget.render(logo(status.running, status.exitNode))
  barWidget.setTooltip("Tailscale · " .. status.tip)
  barWidget.setVisible(true)
end

-- The shared service does the checking. Slow down the default timer, which
-- otherwise wakes the shell four times a second.
noctalia.setUpdateInterval(60000)
noctalia.state.watch("tailscale", render)
render(noctalia.state.get("tailscale"))
