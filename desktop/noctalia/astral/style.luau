local connector = barWidget.outputName()
-- Noctalia centers the middle section independently of the two outer ones.
-- Leave room on both sides for the clock, live readings and status controls.
local function layout()
  local width = 1920
  for _, output in ipairs(noctalia.outputs()) do
    if output.name == connector then width = output.width end
  end
  local center = math.min(math.floor(width * 0.31), math.max(156, width - 2 * 540), 510)
  local segmentWidth
  if width >= 1360 then segmentWidth = width < 1600 and 2 or 2.5 end
  return {
    center = center, step = width < 1480 and 24 or 30,
    segmentWidth = segmentWidth, wide = width >= 1800,
  }
end
return layout
