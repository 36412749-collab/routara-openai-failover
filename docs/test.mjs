import assert from "node:assert/strict";
import {score} from "./calculator.mjs";
const sample = {requests:100,accepted:90,attempts:114,usd:1.8};
const a = score(sample);
assert.equal(a.costPerAccepted, 0.02);
assert.equal(a.acceptance, 0.9);
assert.equal(a.attemptsPerRequest, 1.14);
assert.equal(score({...sample,accepted:64,usd:1.6}).costPerAccepted,0.025);
assert.equal(score({...sample,attempts:210}).costPerAccepted,a.costPerAccepted);
assert.equal(score({...sample,accepted:0}).costPerAccepted,null);
assert.equal(score({...sample,usd:0}).costPerAccepted,0);
for (const x of [{requests:0},{accepted:111},{attempts:79},{attempts:100.5},{usd:-1},{usd:NaN},{accepted:-1}])
  assert.throws(()=>score({...sample,...x}), RangeError);
console.log("14 assertions passed.");
