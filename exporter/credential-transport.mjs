/** Process-local credential transport for the byte-pinned upstream exporter.
 * No upstream files, checkpoint identities, or machine-global HTTP settings change.
 */
import http from 'node:http';
import https from 'node:https';
import {syncBuiltinESMExports} from 'node:module';
import {constants,closeSync,fstatSync,lstatSync,openSync,readFileSync,realpathSync} from 'node:fs';
import {resolve} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';

const PIN='c993ef0243759402694080d2c994488992c32159268a5470c38e55cbb31354f7';
let installed=false;
const bad=()=>{throw new Error('invalid credential transport configuration');};
function keys(value,allowed,required=allowed){
 if(!value||typeof value!=='object'||Array.isArray(value)||Object.keys(value).some(k=>!allowed.includes(k))||required.some(k=>!(k in value)))bad();
}
function privateFile(path,max=65536){
 if(typeof path!=='string'||resolve(path)!==path||realpathSync(path)!==path)bad();
 const st=lstatSync(path);
 if(!st.isFile()||st.nlink!==1||(st.mode&0o777)!==0o600||st.size>max||(process.getuid&&st.uid!==process.getuid()))bad();
 const fd=openSync(path,constants.O_RDONLY|constants.O_NOFOLLOW|constants.O_NONBLOCK);
 try{const opened=fstatSync(fd);if(opened.dev!==st.dev||opened.ino!==st.ino||opened.nlink!==1)bad();
  const body=readFileSync(fd),after=fstatSync(fd);if(body.length>max||after.size!==opened.size||after.mtimeMs!==opened.mtimeMs||after.ctimeMs!==opened.ctimeMs)bad();return body;
 }finally{closeSync(fd);}
}
function cleanUrl(value){
 const u=new URL(value);
 if(u.username||u.password||u.hash||u.search||!['https:','http:'].includes(u.protocol))bad();
 if(u.protocol==='http:'&&!['127.0.0.1','[::1]','localhost'].includes(u.hostname))bad();
 return u;
}
function credential(value){
 keys(value,['token_env','token_file'],[]);
 if(Object.keys(value).length!==1)bad();
 if(value.token_env!==undefined&&(!/^[A-Z_][A-Z0-9_]{0,127}$/.test(value.token_env)))bad();
 if(value.token_file!==undefined)privateFile(value.token_file,8192);
 return ()=>{
  const token=value.token_file===undefined?process.env[value.token_env]:privateFile(value.token_file,8192).toString('utf8').trimEnd();
  if(typeof token!=='string'||!token.length||token.length>8192||!/^[\x21-\x7e]+$/.test(token))bad();
  return token;
 };
}
export function transportConfig(raw,config){
 keys(raw,['schema_version','namespace','source','destination'],['schema_version','namespace']);
 if(raw.schema_version!=='sentinel.exporter-credentials/1'||raw.namespace!==config.namespace||(!raw.source&&!raw.destination))bad();
 const entries=[];
 if(raw.source){
  keys(raw.source,['origin','credential']);const u=cleanUrl(raw.source.origin);
  if(u.href!==u.origin+'/'||u.origin!==config.sourceOrigin)bad();
  entries.push({kind:'source',origin:u.origin,read:credential(raw.source.credential)});
 }
 if(raw.destination){
  keys(raw.destination,['logs_url','credential']);const u=cleanUrl(raw.destination.logs_url);
  if(u.href!==config.endpointUrl)bad();
  entries.push({kind:'destination',urls:new Set(Object.values(config.endpoints)),read:credential(raw.destination.credential)});
 }
 // Resolve references before touching process networking. Secret bytes are never returned.
 for(const entry of entries)entry.read();
 return entries;
}
export function installTransport(entries){
 if(installed)throw new Error('credential transport already active');
 installed=true;
 const saved=[[http,http.request],[https,https.request]];
 for(const [module,request] of saved){
  module.request=function(url,options,callback){
   // The pinned exporter always uses URL + options + callback. Unrelated shapes
   // pass through untouched, and never receive these credentials.
   if(!(url instanceof URL)&&typeof url!=='string')return request.apply(this,arguments);
   const target=new URL(url),method=(options?.method??'GET').toUpperCase();
   const destination=entries.find(e=>e.kind==='destination'&&e.urls.has(target.href)&&method==='POST');
   const source=entries.find(e=>e.kind==='source'&&e.origin===target.origin&&target.pathname.startsWith('/api/')&&method==='GET');
   const selected=destination??source;
   if(!selected)return request.apply(this,arguments);
   if(!options||typeof options!=='object'||Array.isArray(options))return request.apply(this,arguments);
   if(![Object.prototype,null].includes(Object.getPrototypeOf(options))||Reflect.ownKeys(options).some(key=>!['method','headers'].includes(key)))bad();
   if(target.username||target.password)bad();
   const headers={...(options?.headers??{})};
   if(Object.keys(headers).some(k=>['authorization','host'].includes(k.toLowerCase())))bad();
   headers.Authorization='Bearer '+selected.read();
   return request.call(this,url,{...options,headers},callback);
  };
 }
 syncBuiltinESMExports();
 return ()=>{for(const [module,request] of saved)module.request=request;syncBuiltinESMExports();installed=false;};
}
export async function main(args=process.argv.slice(2)){
 if(args[0]!=='--credentials'||!args[1]||args[2]!=='--')throw new Error('usage: credential-transport.mjs --credentials PRIVATE_JSON -- --upstream PINNED_MODULE --evidence-config JSON [exporter flags]');
 const wrapperArgs=args.slice(3),upstreamIndex=wrapperArgs.indexOf('--upstream');
 if(upstreamIndex<0)bad();
 const upstreamPath=realpathSync(wrapperArgs[upstreamIndex+1]);
 if(createHash('sha256').update(readFileSync(upstreamPath)).digest('hex')!==PIN)throw new Error('pinned upstream mismatch');
 const upstream=await import(pathToFileURL(upstreamPath).href);
 const native=[];for(let i=0;i<wrapperArgs.length;i++){
  if(['--upstream','--evidence-config','--identity-receipt','--task-config','--task-state','--fleet-config'].includes(wrapperArgs[i]))i++;
  else native.push(wrapperArgs[i]);
 }
 const options=upstream.parseExporterArgs(native);
 if(options.help){process.stdout.write(options.usage+'\n');return;}
 const cfg=upstream.normalizeConfig(options);
 const entries=transportConfig(JSON.parse(privateFile(resolve(args[1])).toString('utf8')),cfg);
 const restore=installTransport(entries);
 try{const wrapper=await import('./native-evidence.mjs');await wrapper.main(wrapperArgs);}
 finally{restore();}
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url))main().catch(()=>{process.stderr.write('[sentinel-credentials] transport stopped; verify private references and target bindings\n');process.exitCode=1;});
