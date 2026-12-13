import { writeFile } from 'node:fs/promises';
import {test,expect} from '../fixtures/terminal';
import {performance} from 'node:perf_hooks';
test('@performance @blackbox bounded catalog latency baseline',async({request},info)=>{
 for(let i=0;i<5;i++) expect((await request.get('/api/products')).status()).toBe(200);
 const durations:number[]=[];let failures=0;
 async function probe(){const start=performance.now();const response=await request.get('/api/products');durations.push(performance.now()-start);if(response.status()!==200)failures++;}
 const started=performance.now();
 for(let batch=0;batch<10;batch++)await Promise.all(Array.from({length:4},()=>probe()));
 const elapsed=performance.now()-started;durations.sort((a,b)=>a-b);
 const report={environment:'loopback Next development / Django Testing / PostgreSQL 17',samples:durations.length,concurrency:4,p50:durations[Math.ceil(durations.length*.5)-1],p95:durations[Math.ceil(durations.length*.95)-1],max:durations.at(-1),failures,requestsPerSecond:durations.length/(elapsed/1000),budgetMs:1000};
 await writeFile(info.outputPath('performance.json'),JSON.stringify(report,null,2));
 await info.attach('performance.json',{path:info.outputPath('performance.json'),contentType:'application/json'});
 expect(failures).toBe(0);expect(report.p95).toBeLessThan(1000);
});
