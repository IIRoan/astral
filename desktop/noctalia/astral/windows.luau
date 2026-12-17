local change = require("./action.luau")

local function button(title, glyph, click, active)
  return ui.button({
    text = title, glyph = glyph, variant = "ghost", selected = active or false,
    contentAlign = "start", height = 34, width = 280, onClick = click,
  })
end

local function action(title, glyph, command, active)
  return button(title, glyph, function()
    panel.close()
    noctalia.runAsync(command)
  end, active)
end

local function search(title, icon, prefix)
  return action(title, icon, { "noctalia", "msg", "panel-open", "launcher", prefix })
end

local function show(children)
  panel.render(ui.column({ gap = 4, padding = 8, align = "center" }, children))
end

local function columns(id)
  local function move(title, icon, mode)
    return button(title, icon, function()
      panel.close()
      change(mode, id)
    end)
  end
  show({
    button("Back to windows", "chevron-left", onOpen),
    ui.separator({ width = 280 }),
    move("Move column left", "arrow-left", "left"),
    move("Move column right", "arrow-right", "right"),
    move("Toggle maximized column", "maximize", "maximize"),
    search("Move to workspace…", "arrow-bar-to-up", "/send"),
    ui.separator({ width = 280 }),
    action("Close window", "x", { "niri", "msg", "action", "close-window", "--id", tostring(id) }),
  })
end

function onOpen()
  local context = noctalia.state.get("focusMenu") or {}
  local entries = {}
  for _, item in ipairs(context.items or {}) do
    table.insert(entries, action(item.name, item.glyph,
      { "niri", "msg", "action", "focus-window", "--id", tostring(item.id) }, item.active))
  end
  local children = {
    ui.label({ text = if context.number then "Workspace " .. context.number else "Windows", fontWeight = "semibold" }),
  }
  if #entries > 7 then
    table.insert(children, ui.scroll({ width = 294, height = 252, gap = 2, padding = 0 }, entries))
  else
    for _, entry in ipairs(entries) do table.insert(children, entry) end
  end
  table.insert(children, ui.separator({ width = 280 }))
  table.insert(children, search("All windows", "layout-grid", "/win"))
  table.insert(children, search("Bring a window here", "arrow-bar-to-down", "/bring"))
  if context.window then
    table.insert(children, search("Send active window to…", "arrow-bar-to-up", "/send"))
    table.insert(children, button("Column actions", "layout-columns", function() columns(context.window) end))
  end
  show(children)
end
