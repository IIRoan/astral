-- Ask Tailscale once for all bars. The panel publishes its own changes at once.
local publish = require("./tailscale_status.luau")
local busy = false

function update()
  if busy then return end
  busy = noctalia.runAsync({ "tailscale", "status", "--json" }, function(result)
    busy = false
    local status = result.exitCode == 0 and noctalia.json.decode(result.stdout) or nil
    publish(status)
    -- Check less often while Tailscale is missing or its daemon is stopped.
    noctalia.setUpdateInterval(status and 15000 or 60000)
  end)
  if not busy then publish(nil) end
end

function onResume() update() end
noctalia.setUpdateInterval(15000)
