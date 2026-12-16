-- Always pass an argument vector. No window title or app name becomes a command.
return function(mode, id)
  local started = noctalia.runAsync(
    { "python3", "-IS", noctalia.pluginDir() .. "/niri.py", mode, tostring(id) },
    function(result)
      local reply = noctalia.json.decode(result.stdout)
      if result.exitCode ~= 0 or not reply or not reply.ok then
        noctalia.notifyError("Focus", (reply and reply.error) or "The workspace or window is no longer available.")
      end
    end)
  if not started then noctalia.notifyError("Focus", "Could not start the Astral helper") end
end
