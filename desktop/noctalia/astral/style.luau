local connector = barWidget.outputName()
local width = 1920
for _, output in ipairs(noctalia.outputs()) do
  if output.name == connector then width = output.width end
end
return { connector = connector, width = width, compact = width < 1360 }
