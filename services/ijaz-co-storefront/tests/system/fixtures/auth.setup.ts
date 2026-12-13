import { request } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';
export const authDirectory=resolve('../../reports/testing/auth');
export default async function setup() {
  await mkdir(authDirectory,{recursive:true});
  for(const role of ['owner','customer']) {
    const client=await request.newContext({baseURL:'http://127.0.0.1:18766'});
    const csrf=await (await client.get('/api/auth/csrf')).json();
    const response=await client.post('/api/auth/login', {headers:{'X-CSRFToken':csrf.csrfToken,'X-Session-Mode':'cookie'},data:{email:`${role}@example.test`,password:'Isolated-test-only-938!'}});
    const sessionHeader = response.headersArray().find(header => header.name.toLowerCase() === 'set-cookie' && header.value.startsWith('sessionid='));
    if (!sessionHeader || !/SameSite=Strict/i.test(sessionHeader.value) || !/HttpOnly/i.test(sessionHeader.value)) throw new Error('Session response must declare HttpOnly and SameSite=Strict');
    if(response.status()!==200) throw new Error(`Fixture login ${role}: HTTP ${response.status()}`);
    await client.storageState({path:resolve(authDirectory,`${role}.json`)});
    await client.dispose();
  }
}
