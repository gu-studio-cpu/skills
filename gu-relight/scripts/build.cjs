// node build.cjs escena.json visor.html
// gu-relight · desarrollado por Gu Studio · https://www.gu.studio
const fs=require('node:fs'),path=require('node:path')
const [file,dest]=process.argv.slice(2)
if(!file||!dest||!dest.toLowerCase().endsWith('.html'))throw Error('Uso: node build.cjs escena.json visor.html')
const folder=path.dirname(path.resolve(file)),data=JSON.parse(fs.readFileSync(file,'utf8').replace(/^\uFEFF/,''))
function check(v,msg){if(!v)throw Error(msg)}
const unit=x=>Number.isFinite(x)&&x>=0&&x<=1
check(['interior','exterior'].includes(data.type),'type debe ser interior o exterior')
check(data.marca==null||typeof data.marca==='boolean','marca debe ser true o false')
const cfg={title:String(data.title||'Estudio de luz').slice(0,100),type:data.type,marca:data.marca!==false,lights:[],planes:[]}
function image(file){
 check(typeof file==='string'&&file.length,'Falta imagen local')
 const p=fs.realpathSync(path.resolve(folder,file)),rel=path.relative(fs.realpathSync(folder),p)
 check(!rel.startsWith('..')&&!path.isAbsolute(rel),'Guarda cada imagen en la carpeta de la escena o una subcarpeta')
 const b=fs.readFileSync(p)
 const mime=b.readUInt16BE()===65496?'jpeg':b.readUInt32BE()===0x89504e47?'png':b.toString('ascii',8,12)==='WEBP'?'webp':null
 check(mime,'Formato no admitido. Usa PNG, JPEG o WebP.')
 return 'data:image/'+mime+';base64,'+b.toString('base64')
}
cfg.base=image(data.base)
for(const k of ['depth','normal','seg','sky','clean','foreground'])if(data[k])cfg[k]=image(data[k])
check(!data.foreground||data.clean,'La máscara de primer plano requiere fondo limpio')
for(const a of data.lights||[]){
 check(unit(a.x)&&unit(a.y)&&unit(a.radius)&&a.radius>0,'Revisa el centro y radio de cada luz')
 cfg.lights.push({name:String(a.name||'Luz').slice(0,45),x:a.x,y:a.y,radius:a.radius,on:a.on!==false,confine:a.confine===true})
}
check(cfg.lights.length<=12,'Se admiten hasta 12 luces')
for(const a of data.planes||[]){
 check(a.points?.length>=3&&a.points.every(p=>p.length===2&&p.every(unit)),'Polígono incorrecto')
 check(['floor','wall','ceiling','left','right','sky','object'].includes(a.kind),'Orientación desconocida')
 check(a.z==null||unit(a.z),'Profundidad fuera de rango')
 cfg.planes.push({points:a.points,kind:a.kind,z:a.z})
}
const tpl=fs.readFileSync(path.join(__dirname,'../assets/visor.html'),'utf8')
fs.writeFileSync(dest,tpl.replace('/*SCENE*/null',()=>JSON.stringify(cfg).replace(/</g,'\\u003c')),{flag:'wx'})
console.log('Visor creado',dest,'·',cfg.lights.length,'luces ·',cfg.planes.length,'planos ·',cfg.marca?'con la firma de Gu Studio':'sin firma visible (pedido por el usuario)')
console.log('gu-relight · desarrollado por Gu Studio · https://www.gu.studio')
