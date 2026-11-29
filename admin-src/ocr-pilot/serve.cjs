const http=require('node:http'),fs=require('node:fs'),p=require('node:path');
const root=p.resolve(__dirname,'dist');
const mime={'.html':'text/html; charset=utf-8','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.wasm':'application/wasm','.gz':'application/octet-stream'};
const csp="default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; style-src 'self'; img-src 'self' blob: data:; font-src 'self' blob: data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'";
const port=Number(process.env.PORT||4191);
http.createServer((req,res)=>{
 if(req.method!=='GET'||req.headers.host!=='127.0.0.1:'+port){res.writeHead(403);return res.end();}
 let name;try{name=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname);}catch{res.writeHead(400);return res.end();}
 const file=p.resolve(root,'.'+(name==='/'?'/index.html':name));
 if(!file.startsWith(root+p.sep)||!fs.existsSync(file)||!fs.statSync(file).isFile()){res.writeHead(404);return res.end();}
 res.writeHead(200,{'Content-Type':mime[p.extname(file)]||'application/octet-stream','Content-Security-Policy':csp,'X-Content-Type-Options':'nosniff','Cache-Control':'no-store','Referrer-Policy':'no-referrer'});
 fs.createReadStream(file).pipe(res);
}).listen(port,'127.0.0.1',()=>console.log('OCR pilot local: '+port));
