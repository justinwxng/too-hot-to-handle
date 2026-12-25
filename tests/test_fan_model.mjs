import assert from "node:assert/strict"
import fs from "node:fs"
import test from "node:test"
import vm from "node:vm"
import { fileURLToPath } from "node:url"

const source = fs.readFileSync(fileURLToPath(new URL("../FanModel.js", import.meta.url)), "utf8")
const model = vm.runInNewContext(
  `${source}\n;({ sanitizeLabel, parsePayload, ratio, colorRatio, heatColor, degreesPerSecond, visualDegreesPerSecond, runRate, runRateForFan, frameHoldMs, spinDegreesPerSecond, isOverdrive })`,
  {},
)

const markup = '<img src="https://example.invalid/tracker">'
const HW_MIN = 1200
const HW_MAX = 6000
const SCALE_MAX = 5000
const FAST_RPM = 5000
const SPIN_RPM = 4200

test("markup in a label cannot survive as a tag", () => {
  const label = model.sanitizeLabel(markup)
  assert.equal(label.includes("<"), false)
  assert.equal(label.includes(">"), false)
  assert.equal(label.includes('"'), false)
  assert.equal(label.includes("&"), false)
  assert.ok(label.length <= 32)
})

test("a markup-shaped payload is stored as plain text", () => {
  const raw = JSON.stringify({
    ok: true,
    fans: [{
      index: 1,
      label: markup,
      rpm: FAST_RPM,
      minRpm: HW_MIN,
      maxRpm: HW_MAX,
      target: FAST_RPM,
    }],
  })
  const parsed = model.parsePayload(raw)
  assert.equal(parsed.fans[0].label.includes("<"), false)
  assert.equal(parsed.fans[0].rpm, FAST_RPM)
  assert.equal(parsed.tempC, null)
  assert.equal(parsed.mode, "custom")
})

test("rejects speeds and shapes the widget must not draw", () => {
  assert.equal(model.parsePayload(""), null)
  assert.equal(model.parsePayload("x".repeat(4097)), null)
  assert.equal(model.parsePayload('{"ok":true,"fans":[{"index":1,"label":"L","rpm":"4200"}]}'), null)
  assert.equal(model.parsePayload('{"ok":true,"fans":[{"index":3,"label":"L","rpm":1,"minRpm":0,"maxRpm":2,"target":1}]}'), null)
  assert.equal(model.parsePayload('{"ok":false,"fans":[{"index":1}]}'), null)
  const extra = {
    ok: true,
    fans: [1, 2, 3].map((index) => ({
      index, label: "L", rpm: 1, minRpm: 0, maxRpm: 2, target: 1,
    })),
  }
  assert.equal(model.parsePayload(JSON.stringify(extra)), null)
  assert.equal(model.parsePayload('{"ok":true,"tempC":"78","fans":[]}'), null)
  assert.equal(model.parsePayload('{"ok":true,"tempC":201,"fans":[]}'), null)
  const withTemp = model.parsePayload('{"ok":true,"tempC":78,"fans":[]}')
  assert.equal(withTemp.tempC, 78)
  assert.equal(withTemp.fans.length, 0)
  assert.equal(withTemp.mode, "custom")
  const marked = model.parsePayload(JSON.stringify({ ok: true, tempC: 78, mode: markup, fans: [] }))
  assert.equal(marked, null)
  const normal = model.parsePayload('{"ok":true,"tempC":80,"mode":"normal","lowTemp":55,"highTemp":55,"maxTemp":90,"fans":[]}')
  assert.equal(normal.mode, "normal")
  assert.equal(normal.lowTemp, 55)
  assert.equal(normal.maxTemp, 90)
  assert.equal(model.parsePayload('{"ok":true,"tempC":80,"mode":"max","lowTemp":"30","fans":[]}'), null)
})

test("color runs from blue at the slowest speed to red at the fastest", () => {
  assert.equal(model.ratio(HW_MIN, HW_MIN, HW_MAX), 0)
  assert.equal(model.ratio(HW_MAX, HW_MIN, HW_MAX), 1)
  assert.equal(model.ratio(100, HW_MIN, HW_MAX), 0)
  assert.equal(model.ratio(9000, HW_MIN, HW_MAX), 1)
  const slow = model.heatColor(0)
  const mid = model.heatColor(0.5)
  const fast = model.heatColor(1)
  assert.equal(slow.h, 220 / 360)
  assert.equal(fast.h, 0)
  assert.ok(mid.h < slow.h && mid.h > fast.h)
  let previous = model.heatColor(0).h
  for (let step = 1; step <= 10; step += 1) {
    const hue = model.heatColor(step / 10).h
    assert.ok(hue < previous)
    previous = hue
  }
})

test("mbpfan's configured range paints its fastest speed red", () => {
  const atCap = model.colorRatio({
    rpm: FAST_RPM, minRpm: HW_MIN, maxRpm: HW_MAX, scaleMin: HW_MIN, scaleMax: SCALE_MAX,
  })
  assert.equal(atCap, 1)
  assert.equal(model.heatColor(atCap).h, 0)
  const hardwareOnly = model.colorRatio({
    rpm: FAST_RPM, minRpm: HW_MIN, maxRpm: HW_MAX, scaleMin: null, scaleMax: null,
  })
  assert.ok(hardwareOnly > 0.6 && hardwareOnly < 0.8)
  const slow = model.colorRatio({
    rpm: HW_MIN, minRpm: HW_MIN, maxRpm: HW_MAX, scaleMin: HW_MIN, scaleMax: SCALE_MAX,
  })
  assert.equal(slow, 0)
  assert.equal(model.heatColor(slow).h, 220 / 360)
})

test("spin rate is the real rotational speed, drawn slower", () => {
  assert.equal(model.degreesPerSecond(0), 0)
  assert.equal(model.degreesPerSecond(60), 360)
  assert.equal(model.degreesPerSecond(SPIN_RPM), SPIN_RPM * 6)
  assert.equal(model.degreesPerSecond(-1), 0)
  assert.equal(model.degreesPerSecond(100001), 0)
  assert.equal(model.visualDegreesPerSecond(0), 0)
  assert.equal(model.visualDegreesPerSecond(SPIN_RPM), (SPIN_RPM * 6) / 24)
  assert.ok(model.visualDegreesPerSecond(SPIN_RPM) < model.degreesPerSecond(SPIN_RPM))
  assert.equal(model.visualDegreesPerSecond(100001), 0)
})

test("the run jogs at the slowest fan speed and sprints at the fastest", () => {
  assert.equal(model.runRate(0, HW_MIN, SCALE_MAX), 0)
  assert.equal(model.runRate(-1, HW_MIN, SCALE_MAX), 0)
  assert.equal(model.runRate(100001, HW_MIN, SCALE_MAX), 0)
  assert.ok(Math.abs(model.runRate(HW_MIN, HW_MIN, SCALE_MAX) - HW_MIN / SCALE_MAX) < 0.0001)
  assert.equal(model.runRate(FAST_RPM, HW_MIN, SCALE_MAX), 1)
  assert.ok(model.runRate(2000, HW_MIN, SCALE_MAX) < model.runRate(4000, HW_MIN, SCALE_MAX))
  assert.ok(model.runRate(4000, HW_MIN, SCALE_MAX) < 1)
  assert.equal(model.runRate(9000, HW_MIN, SCALE_MAX), 1)
  assert.equal(model.runRate(3000, null, null), 0.22)
  assert.equal(model.runRateForFan(null), 0)
  const atCap = model.runRateForFan({
    rpm: FAST_RPM, minRpm: HW_MIN, maxRpm: HW_MAX, scaleMin: HW_MIN, scaleMax: SCALE_MAX,
  })
  assert.equal(atCap, 1)
  const jogging = model.runRateForFan({
    rpm: HW_MIN, minRpm: HW_MIN, maxRpm: HW_MAX, scaleMin: HW_MIN, scaleMax: SCALE_MAX,
  })
  assert.ok(Math.abs(jogging - HW_MIN / SCALE_MAX) < 0.0001)
  assert.ok(jogging < atCap)
  const slowHold = model.frameHoldMs(jogging)
  const fastHold = model.frameHoldMs(atCap)
  assert.equal(model.frameHoldMs(0), 0)
  assert.ok(slowHold > fastHold * 3)
  assert.equal(fastHold, 80)
  assert.ok(model.spinDegreesPerSecond(jogging) < model.spinDegreesPerSecond(atCap) / 3)
  assert.equal(model.spinDegreesPerSecond(0), 0)
})

test("overdrive triggers strictly above 5000 rpm", () => {
  assert.equal(model.isOverdrive(0), false)
  assert.equal(model.isOverdrive(-1), false)
  assert.equal(model.isOverdrive(100001), false)
  assert.equal(model.isOverdrive(4200), false)
  assert.equal(model.isOverdrive(5000), false)
  assert.equal(model.isOverdrive(5001), true)
  assert.equal(model.isOverdrive(5200), true)
  assert.equal(model.isOverdrive(5400), true)
})