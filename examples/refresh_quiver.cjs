// Only reads market data. Never start the PTA gateway or use a brokerage API.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const {parseEnv} = require('node:util');
async function refresh(root,stage) {
  if (!process.env.QUIVER_API_TOKEN && fs.existsSync(path.join(root,'.env'))) {
    const token = parseEnv(fs.readFileSync(path.join(root,'.env'),'utf8')).QUIVER_API_TOKEN;
    if (token) process.env.QUIVER_API_TOKEN=token;
  }
  if (!process.env.QUIVER_API_TOKEN) throw Error('No Quiver configuration');
  const {quiverGet}=require(path.join(root,'quiver/client.js'));
  const {normaliseRecord}=require(path.join(root,'quiver/insider.js'));
  const {get13FDeltas}=require(path.join(root,'quiver/institutional.js'));
  const cache=path.join(stage,'cache'), cacheDir=path.join(cache,'13f-deltas');
  fs.mkdirSync(cacheDir,{recursive:true});
  const raw=await quiverGet('live/insiders');
  if (!Array.isArray(raw) || !raw.length) throw Error('No insider feed');
  const buys=[];
  for (const row of raw) {
    const buy=normaliseRecord(row);
    if (buy && row.fileDate) buys.push({...buy,fileDate:row.fileDate});
  }
  fs.writeFileSync(path.join(cache,'quiver-insider.json'),JSON.stringify({
    scrapedAt:new Date().toISOString(),count:buys.length,buys}));
  const names=JSON.parse(fs.readFileSync(path.join(stage,'watch.json'),'utf8'));
  // At most four 13F calls per day, rotating through the base and observed universe.
  const offset=Math.floor(Date.now()/86400000)*4;
  for (let j=0; j<Math.min(4,names.length); j++) {
    const sym=names[(offset+j)%names.length];
    if (!/^[A-Z]{1,5}$/.test(sym)) throw Error('Invalid symbol');
    await get13FDeltas(sym,{cacheDir});
  }
}
if (require.main===module) refresh(...process.argv.slice(2)).catch(()=>{
  console.error('Quiver refresh incomplete. Check local access, subscription limits and Node version.');
  process.exitCode=1;
});
module.exports=refresh;
