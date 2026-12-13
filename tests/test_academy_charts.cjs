const test=require("node:test");
const assert=require("node:assert/strict");
const {number,series}=require("../super_professeur/academy/academy-charts.js");
test("strict numeric preview",()=>{assert.equal(number("1/2"),0.5);assert.equal(number("9,81"),9.81);for(const x of ["","0/0","2/0","Infinity","0x10","2+3","1000000001"])assert.ok(Number.isNaN(number(x)));});
test("four physical models",()=>{
  assert.equal(series("constant-acceleration-v1",{velocity:"0",acceleration:"2",seconds:"5"}).marker.y,25);
  assert.equal(series("kinetic-energy-v1",{mass:"10",velocity:"17"}).marker.y,1445);
  assert.equal(series("ohm-law-v1",{current:"2",resistance:"5"}).marker.y,10);
  assert.equal(series("pendulum-small-angle-squared-v1",{length:"2",gravity:"10"}).marker.y,0.2);
});
test("negative domains and zero curves",()=>{
  const d=series("kinetic-energy-v1",{mass:"2",velocity:"-3"});assert.equal(d.marker.y,9);assert.ok(d.from< -3);assert.equal(d.to,0);
  const zero=series("ohm-law-v1",{current:"0",resistance:"0"});assert.ok(zero.maxY>zero.minY);
  const neg=series("constant-acceleration-v1",{velocity:"-2",acceleration:"-1",seconds:"2"});assert.ok(neg.minY<=-6);assert.equal(neg.maxY,0);
});
test("invalid parameters abstain",()=>{assert.equal(series("kinetic-energy-v1",{mass:"0",velocity:"2"}),null);assert.equal(series("constant-acceleration-v1",{velocity:"1",acceleration:"2",seconds:"-1"}),null);assert.equal(series("pendulum-small-angle-squared-v1",{length:"2",gravity:"0"}),null);assert.equal(series("ohm-law-v1",{current:"1",resistance:"-1"}),null);assert.equal(series("unknown",{}),null);});
