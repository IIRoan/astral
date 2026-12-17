-- One instance per bar. Use Niri's local active window even on an unfocused output.
local layout = require("./style.luau")
local connector = barWidget.outputName()
-- The image installs Inter through fontconfig. Registering it inside every
-- widget can exhaust the script's startup budget on a slow machine. Only a
-- standalone copy of the plugin contains a private font.
local font = "fonts/InterVariable.ttf"
if noctalia.fileInfo(noctalia.pluginDir() .. "/" .. font) then noctalia.loadFont(font) end
local workspaces, windows = {}, {}
local selected, hovered
local apps = {
  ["app.zen_browser.zen"] = { "Zen Browser", "world" },
  ["org.gnome.Nautilus"] = { "Files", "folder" },
  ["org.gnome.TextEditor"] = { "Text Editor", "file-text" },
  ["org.gnome.Calendar"] = { "Calendar", "calendar" },
  ["foot"] = { "Terminal", "terminal-2" },
  ["footclient"] = { "Terminal", "terminal-2" },
  ["sh.zeron.app"] = { "Zeron", "app-window" },
  ["dev.zed.Zed"] = { "Zed", "file-text" },
  ["firefox"] = { "Firefox", "brand-firefox" },
  ["com.spotify.Client"] = { "Spotify", "music" },
}

local function describe(window)
  if not window then return "Desktop", "device-desktop", "" end
  local id = window.app_id or ""
  local app = apps[id]
  local name = if app then app[1] else string.match(id, "[^.]+$") or "Window"
  local title = string.gsub(window.title or "", "%c", " ")
  for _, separator in ipairs({ " — ", " – ", " - " }) do
    local suffix = separator .. name
    if string.sub(title, -#suffix) == suffix then
      title = string.sub(title, 1, -#suffix - 1)
      break
    end
  end
  if string.lower(title) == string.lower(name) or title == id or (id == "footclient" and title == "foot") then
    title = ""
  end
  return name, if app then app[2] else "app-window", title
end

local function localWindows()
  local list = {}
  for _, window in pairs(windows) do
    if selected and window.workspace_id == selected.id then table.insert(list, window) end
  end
  -- Follow the on-screen column order and keep floating windows reachable.
  table.sort(list, function(a, b)
    local x = a.layout and a.layout.pos_in_scrolling_layout or {}
    local y = b.layout and b.layout.pos_in_scrolling_layout or {}
    for i = 1, 2 do
      if x[i] ~= y[i] then return (x[i] or math.huge) < (y[i] or math.huge) end
    end
    return a.id < b.id
  end)
  return list
end

local function focusSpace(id)
  require("./action.luau")("focus", id)
end

local function launcher()
  noctalia.runAsync({ "noctalia", "msg", "panel-toggle", "launcher" })
end

local function menu()
  local items = {}
  for _, win in ipairs(localWindows()) do
    local name, glyph, title = describe(win)
    table.insert(items, {
      id = win.id, name = if title == "" then name else title,
      glyph = glyph, active = selected.active_window_id == win.id,
    })
  end
  noctalia.state.set("focusMenu", {
    items = items, number = selected and selected.idx, window = selected and selected.active_window_id,
  })
  noctalia.togglePanel("iiroan/astral:windows")
end

local function render()
  local function fill(key) return if key == hovered then "surface_container" else nil end
  local function glyph(name, opacity)
    return ui.glyph({ name = name, size = 16, color = "on_surface_variant", opacity = opacity or 1 })
  end
  local function label(text, maxWidth, primary)
    return ui.label({
      text = text, maxWidth = maxWidth, maxLines = 1,
      color = if primary then "on_surface" else "on_surface_variant",
      fontWeight = if primary then "semibold" else "medium",
    })
  end
  local row = {}
  local function add(child) table.insert(row, child) end
  local screen = layout()
  local width, step = screen.center, screen.step
  local controlHeight = 26
  local visible = math.min(#workspaces, math.max(3, math.floor((width - 205) / step)))
  local current = table.find(workspaces, selected) or 1
  local first = math.clamp(current - math.floor(visible / 2), 1, #workspaces - visible + 1)
  for i = first, first + visible - 1 do
    local ws = workspaces[i]
    local active = ws == selected
    local key = "workspace-" .. ws.id
    add(ui.row({
      key = key, width = step - 2, height = controlHeight, radius = 5,
      align = "center", justify = "center", fill = if active then "hover" else fill(key),
      tooltip = "Workspace " .. ws.idx,
      onClick = function() focusSpace(ws.id) end, onHover = "onHover",
    }, {
      ui.label({
        text = tostring(ws.idx), color = if active then "primary" else "on_surface_variant",
        fontWeight = if active then "semibold" else "medium",
      }),
    }))
  end
  add(ui.box({ width = 4, height = 1 }))
  add(ui.box({ width = 1, height = 16, fill = "on_surface", opacity = 0.15 }))
  local name, icon, title = describe(selected and windows[selected.active_window_id])
  local remaining = width - visible * step
  local compact = remaining < 300
  local textWidth = remaining - (if compact then 90 else 225)
  local app = { glyph(icon) }
  if not compact or (title == "" and textWidth >= 48) then
    table.insert(app, label(name, if compact then textWidth else 110, false))
  end
  add(ui.row({
    key = "app", gap = 7, height = controlHeight, align = "center", paddingH = 8, fill = fill("app"), radius = 5,
    onClick = menu, onHover = "onHover", tooltip = name .. " · Windows and actions",
  }, app))
  if not compact then add(glyph("chevron-right", 0.8)) end
  local searchItems = {}
  if not compact or (title ~= "" and textWidth >= 48) then
    table.insert(searchItems, label(if title == "" then "Search" else title, textWidth, title ~= ""))
  end
  table.insert(searchItems, ui.box({ flexGrow = 1, height = 1 }))
  table.insert(searchItems, glyph("search"))
  add(ui.row({
    key = "search", gap = 6, height = controlHeight, align = "center", paddingH = 6, flexGrow = 1,
    fill = fill("search"), radius = 5, onClick = launcher, onHover = "onHover",
    tooltip = if title == "" then "Search apps and windows" else title,
  }, searchItems))
  barWidget.render(ui.row({
    width = width, height = controlHeight, gap = 2, align = "center",
  }, row))
end

function onHover(state, key)
  hovered = if state == "true" then key else nil
  render()
end

function onClick() launcher() end
function onRightClick() menu() end

function onScroll(axis, steps, startsGesture)
  if not selected or not startsGesture or steps == 0 then return end
  local direction = if steps > 0 then 1 else -1
  if hovered and string.sub(hovered, 1, 10) == "workspace-" then
    local index = table.find(workspaces, selected)
    focusSpace(workspaces[(index - 1 + direction) % #workspaces + 1].id)
    return
  end
  local list = localWindows()
  if #list < 2 then return end
  for i, win in ipairs(list) do
    if win.id == selected.active_window_id then
      local target = list[(i - 1 + direction) % #list + 1]
      noctalia.runAsync({ "niri", "msg", "action", "focus-window", "--id", tostring(target.id) })
      return
    end
  end
end

local function event(kind, data)
  if kind == "WorkspacesChanged" then
    workspaces, selected = {}, nil
    for _, ws in ipairs(data.workspaces) do
      if ws.output == connector then
        table.insert(workspaces, ws)
        if ws.is_active then selected = ws end
      end
    end
    table.sort(workspaces, function(a, b) return a.idx < b.idx end)
  elseif kind == "WorkspaceActivated" then
    for _, ws in ipairs(workspaces) do
      if ws.id == data.id then selected = ws end
    end
  elseif kind == "WorkspaceActiveWindowChanged" then
    for _, ws in ipairs(workspaces) do
      if ws.id == data.workspace_id then ws.active_window_id = data.active_window_id end
    end
    if not selected or selected.id ~= data.workspace_id then return end
  elseif kind == "WindowsChanged" then
    windows = {}
    for _, win in ipairs(data.windows) do windows[win.id] = win end
  elseif kind == "WindowOpenedOrChanged" then
    local win = data.window
    windows[win.id] = win
    if not selected or selected.active_window_id ~= win.id then return end
  elseif kind == "WindowClosed" then
    windows[data.id] = nil
    if not selected or selected.active_window_id ~= data.id then return end
  elseif kind == "WindowLayoutsChanged" then
    for _, pair in ipairs(data.changes) do
      if windows[pair[1]] then windows[pair[1]].layout = pair[2] end
    end
    return
  elseif kind == "reset" then
    workspaces, windows, selected = {}, {}, nil
  else
    return
  end
  render()
end

function onConfigChanged() render() end
render()
noctalia.compositor.subscribe({}, event)
