-- Keep one copy of each two-second reading in memory for up to five minutes.
local history = {}

local function clear(points)
  for i = #points, 1, -1 do points[i] = nil end
end

function history.append(points, now, stamp, watts)
  local last = points[#points]
  if not stamp or math.abs(now - stamp) > 6 or not (watts and watts >= 0 and watts < 1000) then
    if not last then return false end
    clear(points)
    return true
  end
  if last and last.at == stamp then return false end
  -- Never draw a line across suspend, a stopped sampler or a clock change.
  if last and (stamp < last.at or stamp - last.at > 4) then clear(points) end
  while points[1] and stamp - points[1].at >= 300 do table.remove(points, 1) end
  table.insert(points, { at = stamp, watts = watts })
  return true
end

local function normalized(samples, scale)
  if #samples < 2 then return {} end
  local result = {}
  for i, point in ipairs(samples) do result[i] = point.watts / scale end
  -- Noctalia 5.7's static graph starts at index 3 (zero-based) and draws
  -- one extrapolated value on the right. Clamp both ends to measured data.
  for _ = 1, 3 do table.insert(result, 1, result[1]) end
  table.insert(result, result[#result])
  return result
end

function history.sampleAt(series, fraction)
  local count = #series.samples
  local index = math.floor(fraction * (#series.values - 3) + 0.5) + 1
  return series.samples[math.max(1, math.min(count, index))]
end

function history.summary(points, seconds)
  local last = points[#points]
  if not last then return nil end
  local samples, sum, peak = {}, 0, 0
  for _, point in ipairs(points) do
    if last.at - point.at < seconds then
      table.insert(samples, point)
      sum = sum + point.watts
      peak = math.max(peak, point.watts)
    end
  end
  local scale = math.max(5, math.ceil(peak / 5) * 5)
  return {
    current = last.watts, average = sum / #samples, peak = peak,
    samples = samples, scale = scale, values = normalized(samples, scale),
  }
end

return history
