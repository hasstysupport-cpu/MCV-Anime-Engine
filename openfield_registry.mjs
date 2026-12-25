import {readFileSync,writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {upsertElement,addVersion,lockElement,getElement,resolveHandles,elementsToRefs,buildManifest} from './vendor/openfield/elements.js';
import {orderAndCap,referenceLegend} from './vendor/openfield/refs.js';
const [,,input,output]=process.argv;
if(!process.env.OPENFIELD_HOME)throw Error('OPENFIELD_HOME required');
const data=JSON.parse(readFileSync(input,'utf8'));
const hash=p=>createHash('sha256').update(readFileSync(p)).digest('hex');
for(const e of data.elements){
 const old=getElement(data.project,e.handle);
 if(old?.status==='locked'){
   const path=old.versions.find(v=>v.versionNo===old.currentVersion)?.storagePath;
   if(!path||hash(path)!==hash(e.file)||old.description!==e.description)throw Error('Locked element changed: '+e.handle+'; create a new revision');
 }else{
   upsertElement(data.project,e);
   addVersion(data.project,e.handle,readFileSync(e.file),{ext:'png',source:'generated'});
   lockElement(data.project,e.handle);
 }
}
const shots=data.shots.map(s=>{
 const elements=resolveHandles(data.project,s.mentions);
 if(elements.length!==s.expected||elements.some(e=>e.status!=='locked'))throw Error('Missing/unlocked @element: '+s.id);
 const refs=orderAndCap(elementsToRefs(elements)).kept;
 return {...s,refs:refs.map(r=>({...r,sha256:hash(r.src)})),legend:referenceLegend(refs)};
});
writeFileSync(output,JSON.stringify({project:data.project,elements:buildManifest(data.project),shots},null,2));
