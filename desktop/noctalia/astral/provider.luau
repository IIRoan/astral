-- Each provider has its own runtime. Only ask Niri for a snapshot on demand.
local function provider(mode)
  local helper = noctalia.pluginDir() .. "/niri.py"
  local rows, refreshed, pending = nil, 0, nil

  local function hint(query, title)
    launcher.setResults(query, { { id = "hint", title = title, glyph = "info-circle" } })
  end

  local function filter(query)
    if #rows == 0 then
      local empty = if mode == "bring" then "No windows on other workspaces" else "No other workspace available"
      hint(query, empty)
      return
    end

    local results = {}
    local byNumber = mode == "send" and string.match(query, "^%d+$")
    for _, row in ipairs(rows) do
      -- A display name like HDMI-A-1 must not match a request for workspace 1.
      local score
      if byNumber then
        score = if row.number == query then 1 else nil
      else
        score = if query == "" then 0 else noctalia.fuzzyScore(query, row.search)
      end
      if score then
        table.insert(results, {
          id = row.id, title = row.title, subtitle = row.subtitle, icon = row.icon, score = score,
        })
      end
    end
    launcher.setResults(query, results)
  end

  local function query(text)
    if not noctalia.getenv("NIRI_SOCKET") then
      hint(text, "Astral needs a Niri session")
      return
    end
    if pending then
      pending = text
      return
    end
    if rows and noctalia.nowMs() - refreshed < 750 then
      filter(text)
      return
    end

    -- Coalesce keystrokes while the asynchronous request is in flight.
    pending = text
    local started = noctalia.runAsync({ "python3", "-IS", helper, mode }, function(result)
      local latest = pending
      pending = nil
      local data = noctalia.json.decode(result.stdout)
      if result.exitCode ~= 0 or not data then
        hint(latest, "Could not read Niri workspaces")
      elseif data.error then
        hint(latest, data.error)
      else
        rows, refreshed = data.rows, noctalia.nowMs()
        filter(latest)
      end
    end)
    if not started then
      pending = nil
      hint(text, "Could not start the Astral helper")
    end
  end

  local function activate(id)
    if id == "hint" then return end
    rows = nil
    -- Pass only the numeric selection token. Window titles never become commands.
    local started = noctalia.runAsync({ "python3", "-IS", helper, mode, id }, function(result)
      local data = noctalia.json.decode(result.stdout)
      if result.exitCode ~= 0 or not data or data.error then
        noctalia.notifyError("Astral", (data and data.error) or "Could not move the window")
      end
    end)
    if not started then noctalia.notifyError("Astral", "Could not start the Astral helper") end
  end

  return query, activate
end

return provider
