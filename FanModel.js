// Pure checks for the fan reader payload, the blue-to-red speed color,
// and how fast the run animation plays. The panel and the bar both use
// this, and tests load the same file.

var RPM_CEILING = 100000
var TEMP_CEILING = 200
var PAYLOAD_LIMIT = 4096
var LABEL_MAX = 32
// The panel number is the real RPM. The drawing turns this many times
// slower so the blades stay visible instead of blurring into a disk.
var VISUAL_SLOWDOWN = 24

function isRpm(value) {
  if (typeof value !== "number" || !isFinite(value)) return false
  if (Math.floor(value) !== value) return false
  return value >= 0 && value <= RPM_CEILING
}

function optionalRpm(value) {
  if (value === null) return null
  return isRpm(value) ? value : undefined
}

function optionalTemp(value) {
  if (value === null || value === undefined) return null
  if (!isRpm(value) || value > TEMP_CEILING) return undefined
  return value
}

// Drop markup characters and control bytes. Display text also sets
// Text.PlainText; this keeps a label from carrying a tag into any sink.
function sanitizeLabel(raw) {
  if (typeof raw !== "string") return ""
  var kept = []
  var limit = raw.length < 256 ? raw.length : 256
  for (var i = 0; i < limit; i++) {
    var code = raw.charCodeAt(i)
    var char = raw.charAt(i)
    if (code < 32 || code === 127) continue
    if (char === "<" || char === ">" || char === "&" || char === "\"" || char === "'" || char === "`" || char === "\\" || char === "{" || char === "}") continue
    kept.push(char)
  }
  return kept.join("").replace(/\s+/g, " ").replace(/^\s+|\s+$/g, "").slice(0, LABEL_MAX)
}

function fanFrom(entry) {
  if (!entry || typeof entry !== "object" || Array.isArray(entry)) return null
  if (entry.index !== 1 && entry.index !== 2) return null
  if (!isRpm(entry.rpm)) return null
  var minRpm = optionalRpm(entry.minRpm)
  var maxRpm = optionalRpm(entry.maxRpm)
  var target = optionalRpm(entry.target)
  if (minRpm === undefined || maxRpm === undefined || target === undefined) return null
  if (typeof entry.label !== "string") return null
  var scaleMin = entry.scaleMin === undefined ? null : optionalRpm(entry.scaleMin)
  var scaleMax = entry.scaleMax === undefined ? null : optionalRpm(entry.scaleMax)
  if (scaleMin === undefined || scaleMax === undefined) return null
  return {
    index: entry.index,
    label: sanitizeLabel(entry.label),
    rpm: entry.rpm,
    minRpm: minRpm,
    maxRpm: maxRpm,
    target: target,
    scaleMin: scaleMin,
    scaleMax: scaleMax
  }
}

// Null when the payload is not a small, well-typed reading. An explicit
// unavailable reading is { fans: [] }.
function parsePayload(raw) {
  if (typeof raw !== "string" || raw.length === 0 || raw.length > PAYLOAD_LIMIT) return null
  var data
  try {
    data = JSON.parse(raw)
  } catch (e) {
    return null
  }
  if (!data || typeof data !== "object" || Array.isArray(data)) return null
  if (data.ok !== true && data.ok !== false) return null
  if (!Array.isArray(data.fans) || data.fans.length > 2) return null
  var tempC = optionalTemp(data.tempC)
  if (tempC === undefined) return null
  var mode = data.mode === undefined ? "custom" : data.mode
  if (mode !== "normal" && mode !== "max" && mode !== "custom") return null
  var lowTemp = optionalTemp(data.lowTemp)
  var highTemp = optionalTemp(data.highTemp)
  var maxTemp = optionalTemp(data.maxTemp)
  if (lowTemp === undefined || highTemp === undefined || maxTemp === undefined) return null
  var reading = {
    fans: [],
    tempC: tempC,
    mode: mode,
    lowTemp: lowTemp,
    highTemp: highTemp,
    maxTemp: maxTemp
  }
  if (data.ok === false) return data.fans.length === 0 ? reading : null
  var fans = []
  var seen = {}
  for (var i = 0; i < data.fans.length; i++) {
    var fan = fanFrom(data.fans[i])
    if (!fan || seen[fan.index]) return null
    seen[fan.index] = true
    fans.push(fan)
  }
  reading.fans = fans
  return reading
}

// 0 at the fan's slowest speed, 1 at its fastest. Missing ends stay at 0
// so an unknown range is blue rather than a guessed red.
// Prefer the range mbpfan is configured to use. Otherwise the hardware
// slowest and fastest speeds.
function colorRatio(fan) {
  if (!fan) return 0
  var minRpm = fan.minRpm
  var maxRpm = fan.maxRpm
  if (isRpm(fan.scaleMin) && isRpm(fan.scaleMax) && fan.scaleMax > fan.scaleMin) {
    minRpm = fan.scaleMin
    maxRpm = fan.scaleMax
  }
  return ratio(fan.rpm, minRpm, maxRpm)
}

function ratio(rpm, minRpm, maxRpm) {
  if (!isRpm(rpm) || !isRpm(minRpm) || !isRpm(maxRpm)) return 0
  if (maxRpm <= minRpm) return rpm >= maxRpm ? 1 : 0
  var t = (rpm - minRpm) / (maxRpm - minRpm)
  if (t < 0) return 0
  if (t > 1) return 1
  return t
}

// Hue runs from blue (220) through cyan, green, and yellow to red (0).
// h is the 0..1 value Qt.hsla expects.
function heatColor(t) {
  var clamped = t < 0 ? 0 : (t > 1 ? 1 : t)
  return { h: (220 * (1 - clamped)) / 360, s: 0.82, l: 0.56 }
}

// One revolution is 360 degrees and one minute is 60 seconds.
function degreesPerSecond(rpm) {
  if (!isRpm(rpm) || rpm <= 0) return 0
  return rpm * 6
}

function visualDegreesPerSecond(rpm) {
  var full = degreesPerSecond(rpm)
  if (!(full > 0)) return 0
  return full / VISUAL_SLOWDOWN
}

// Playback of the run, as a fraction of the clip's own timing.
// 0 holds a frame. 1 is the clip at the fan's top speed. The fraction
// is this fan's rpm over that top speed, so the run matches the fan.
var RUN_SLOW = 0.22

function configuredRange(fan) {
  if (!fan) return null
  var minRpm = fan.minRpm
  var maxRpm = fan.maxRpm
  if (isRpm(fan.scaleMin) && isRpm(fan.scaleMax) && fan.scaleMax > fan.scaleMin) {
    minRpm = fan.scaleMin
    maxRpm = fan.scaleMax
  }
  return { minRpm: minRpm, maxRpm: maxRpm }
}

function runRate(rpm, minRpm, maxRpm) {
  if (!isRpm(rpm) || rpm <= 0) return 0
  if (!isRpm(maxRpm) || maxRpm <= 0) return RUN_SLOW
  var t = rpm / maxRpm
  if (t > 1) t = 1
  return t
}

function runRateForFan(fan) {
  var range = configuredRange(fan)
  if (!range) return 0
  return runRate(fan.rpm, range.minRpm, range.maxRpm)
}

// How long one run frame stays up. Rate 1 is the wheel clip's own 100ms
// frame. A slower fan holds the frame longer, down to a jog at the slow end.
function frameHoldMs(rate) {
  if (typeof rate !== "number" || !(rate > 0)) return 0
  var ms = Math.round(80 / rate)
  if (ms < 45) return 45
  if (ms > 700) return 700
  return ms
}

// Spinner turn rate for the same pace. Full pace is a readable spin.
// The slow pace is the same fraction, so the blades and the run agree.
function spinDegreesPerSecond(rate) {
  if (typeof rate !== "number" || !(rate > 0)) return 0
  return 320 * rate
}

// Overdrive triggers strictly above 5,000 RPM (winter ski windstorm & forced dark mode).
var OVERDRIVE_RPM = 5000

function isOverdrive(rpm) {
  return isRpm(rpm) && rpm > OVERDRIVE_RPM
}
