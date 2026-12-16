-- Standalone CPU package power dropdown, using the shell's controls and palette.
local history = require("./power_history.luau")
local width, inner = 404, 380
local opened, span, cursor = false, 60, nil
local points, limits = {}, {}
local series
local render

local function label(text, size, color, weight)
  return ui.label({ text = text, fontSize = size, color = color or "on_surface",
    fontWeight = weight or "normal", maxLines = 1 })
end

local function space()
  return ui.box({ height = 1, flexGrow = 1 })
end

local function watts(number)
  return if number then string.format("%.1f W", number) else "—"
end

local function rangeButton(seconds, text)
  return ui.button({
    text = text, selected = span == seconds, variant = "ghost", width = 64,
    height = 30, fontSize = 13, onClick = function()
      span, cursor = seconds, nil
      series = history.summary(points, span)
      render()
    end,
  })
end

local function graph(accent)
  if not series or #series.values < 4 then
    return ui.row({ width = inner, height = 88, align = "center", justify = "center" }, {
      label(if series then "Collecting samples…" else "Waiting for CPU power data", 13, "on_surface_variant"),
    })
  end
  return ui.graph({
    key = "plot-" .. span, width = inner, height = 88, values = series.values,
    color = accent, lineWidth = 0.75, fillOpacity = 0.15,
    onPointerMove = "onGraphMove", onPointerLeave = "onGraphLeave",
  })
end

local function reading(name, number)
  return ui.row({ align = "center", gap = 6 }, {
    label(name, 13, "on_surface_variant"), label(watts(number), 13, "on_surface", "medium"),
  })
end

local function detail()
  if not series then return "—" end
  if cursor then
    local point = history.sampleAt(series, cursor)
    return noctalia.formatTime("%H:%M:%S", point.at) .. "  " .. watts(point.watts)
  end
  local samples = series.samples
  return noctalia.formatTime("%H:%M:%S", samples[1].at) .. " – " ..
    noctalia.formatTime("%H:%M:%S", samples[#samples].at)
end

render = function()
  if not opened then return end
  local accent = "primary"
  panel.render(ui.column({ gap = 12, width = width }, {
    ui.row({ width = width, height = 32, align = "center", gap = 4 }, {
      label("CPU package power", 16, "primary", "bold"), space(),
      rangeButton(60, "1 min"), rangeButton(300, "5 min"), ui.box({ width = 4, height = 1 }),
      ui.button({ glyph = "x", variant = "outline", width = 32, height = 32, glyphSize = 14,
        tooltip = "Close", onClick = function() panel.close() end }),
    }),
    ui.column({ width = width, gap = 6, padding = 12, radius = 12,
      fill = "surface_container", border = "outline_variant", borderWidth = 1 }, {
      ui.row({ width = inner, align = "center", gap = 6 }, {
        ui.glyph({ name = "bolt", size = 20, color = accent }),
        label(watts(series and series.current), 20, accent, "semibold"), space(),
        reading("Avg", series and series.average), ui.box({ width = 8, height = 1 }),
        reading("Peak", series and series.peak),
      }),
      graph(accent),
      ui.row({ width = inner, align = "center" }, {
        label(detail(), 12, if cursor then accent else "on_surface_variant"), space(),
        label(if series then "0–" .. series.scale .. " W" else "—", 12, "on_surface_variant"),
      }),
      ui.separator({ width = inner, height = 10 }),
      ui.row({ width = inner, align = "center" }, {
        reading("Sustained limit", limits[1]), space(), reading("Boost limit", limits[2]),
      }),
    }),
  }))
end

function onGraphMove(x)
  local nextPosition = math.clamp(tonumber(x), 0, 1)
  local changed = not cursor or not series or history.sampleAt(series, cursor) ~= history.sampleAt(series, nextPosition)
  cursor = nextPosition
  if changed then render() end
end

function onGraphLeave()
  cursor = nil
  render()
end

local function show(data)
  if not opened then return end
  points = data or {}
  series = history.summary(points, span)
  render()
  -- The kernel exposes active profile limits separately from the sampled usage.
  for i = 1, 2 do
    local path = "/sys/class/powercap/intel-rapl:0/constraint_" .. (i - 1) .. "_power_limit_uw"
    noctalia.readFileAsync(path, function(contents)
      if not opened then return end
      local microwatts = tonumber(contents or "")
      local value = if microwatts and microwatts > 0 then microwatts / 1000000 else nil
      if limits[i] ~= value then
        limits[i] = value
        render()
      end
    end)
  end
end

function onOpen()
  opened, cursor, limits = true, nil, {}
  points, series = {}, nil
  render()
  noctalia.state.set("powerVisible", true)
end

function onClose()
  opened, cursor = false, nil
  noctalia.state.set("powerVisible", false)
end

noctalia.state.watch("powerHistory", show)
