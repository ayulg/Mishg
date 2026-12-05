import {defineConfig,loadEnv} from 'vite';
import react from '@vitejs/plugin-react';
export default defineConfig(({mode})=>{
 const env=loadEnv(mode,process.cwd(),'');
 return {plugins:[react()],server:{host:'localhost',port:5180,strictPort:true,proxy:{
  '/case-api':{target:env.CASE_PROXY_TARGET||'http://127.0.0.1:8000',changeOrigin:true,rewrite:p=>p.replace(/^\/case-api/,'')},
  '/ai-api':{target:env.AI_PROXY_TARGET||'http://127.0.0.1:8001',changeOrigin:true,rewrite:p=>p.replace(/^\/ai-api/,'')}
 }}};
});
