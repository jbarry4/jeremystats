// CCF coordinates are in micrometers, positive posterior, ventral and right.
const atlas=db.atlas;
let projection=null,pending=0,volume=null,loading=null,mapTimer=null;
const mapInk=["#38586a","#273f54","#7495a2","#36678a","#a0d9fc","#278280","#2ba595","#d79f64","#ffb381","#9d6994","#cb9355","#7669ad","#665c9e","#a46281","#334d60","#274558"].map(h=>parseInt(h.slice(1),16));
async function decompress(){
 const bytes=Uint8Array.from(atob(atlas.data),c=>c.charCodeAt(0));
 const buf=await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
 if(buf.byteLength!==atlas.shape.reduce((a,b)=>a*b))throw new Error("Atlas dimensions");
 return new Uint8Array(buf)
}
function voxel(a,z,x){
 const i=Math.round((a-atlas.origin[0])/atlas.um),j=Math.round(z/atlas.um),k=Math.round(x/atlas.um);
 const [ni,nj,nk]=atlas.shape;
 return i<0||i>=ni||j<0||j>=nj||k<0||k>=nk?16:volume[(i*nj+j)*nk+k]
}
function discardProjection(msg){
 projection=null;$("position").textContent=msg;$("bands").replaceChildren();$("condition").textContent="";
 for(const k of ["coronal","sagittal"]){const cv=$(k);cv.width=0;cv.onpointerdown=null}
}
function pointAt(p,v,d){return {a:p.a+d*v.a,z:p.z+d*v.z,x:p.x+d*v.x}}
function sliceThroughTrack(front,track,v,height,span){
 // An oblique cut contains the complete shaft. The other dimension follows its tilt.
 const view=document.createElement("canvas"),sz=atlas.um;
 const h=Math.round(height/sz),w=Math.round((front?4850:4450)/sz);
 const mid=pointAt(track,v,span*.5);
 const base=Math.round(((front?mid.x:mid.a)/sz-w*.5))*sz;
 view.width=w;view.height=h;
 const context=view.getContext("2d"),im=context.createImageData(w,h);
 const prior=new Uint8Array(w);prior.fill(16);
 for(let i=0;i<h;i++){
 const dv=i*sz,axis=pointAt(track,v,(dv-track.z)/v.z);let prev=16;
 for(let j=0;j<w;j++){
 const pos=base+j*sz;
 const k=front?voxel(axis.a,dv,pos):voxel(pos,dv,axis.x);
 const edge=prev!==k||prior[j]!==k;prev=k;prior[j]=k;
 if(k>=16)continue;
 const rgb=mapInk[k],id=4*(i*w+j);
 for(let t=0;t<3;t++)im.data[id+t]=Math.min(255,((rgb>>(16-8*t))&255)+(edge?18:0));
 im.data[id+3]=255
 }}
 context.putImageData(im,0,0);return {view,w,h,base}
}
async function project(){
 const token=++pending;
 const ap=+$("ap").value,ml=+$("ml").value;
 $("apval").value=ap.toFixed(2)+" mm";$("mlval").value=ml.toFixed(2)+" mm";
 if(!volume){loading??=decompress();volume=await loading}
 if(token!==pending)return;
 if(["tiltAP","tiltML","lastRow"].some(k=>!$(k).validity.valid))
   return discardProjection("Check the tilt and depth settings.");
 const aa=Math.tan(+$("tiltAP").value*Math.PI/180),xx=Math.tan(+$("tiltML").value*Math.PI/180);
 const norm=Math.hypot(aa,xx,1),v={a:-aa/norm,x:xx/norm,z:1/norm};
 const depth=s.depth.map(d=>d-s.depth[0]),span=depth[n-1];
 const known=$("lastRow").value!=="",deepest=+$("lastRow").value;
 if(known&&deepest<span)return discardProjection("The last row is shallower than this shank’s recorded span.");
 const origin={a:atlas.bregma[0]-ap*1000,z:0,x:atlas.bregma[2]+ml*1000};
 while(origin.z<7000&&voxel(origin.a,origin.z,origin.x)===16)origin.z+=atlas.um;
 if(origin.z>=7000)return discardProjection("No brain surface at these coordinates.");
 const scores=s.probability.map(a=>a.concat(0).map(p=>Math.log(.02+p)/12));
 const paths=[];let peak=-Infinity;
 const nominal=pointAt(origin,v,known?deepest-span:0);
 const maxDV=7000-v.z*span;
 const ends=pointAt(nominal,v,span);
 const eligible=s.bad.filter(k=>!k).length;
 const amin=known?-600:0,amax=known?600:maxDV-origin.z;
 for(let dz=amin;dz<=amax;dz+=known?50:25){
 const pos=known?{...nominal,z:nominal.z+dz}:pointAt(nominal,v,dz/v.z);
 if(pos.z<0||pos.z>maxDV)continue;
 for(let da=-300;da<=300;da+=100)for(let dx=-300;dx<=300;dx+=100){
 const a=pos.a+da,x=pos.x+dx,z=pos.z;
 let score=-.5*((da*da+dx*dx)/30625+(known?dz*dz/90000:0)),outside=0;
 for(let j=0;j<n;j++){
 if(s.bad[j])continue;
 const d=depth[j],k=voxel(a+v.a*d,z+v.z*d,x+v.x*d);
 if(k===16)outside++;
 score+=scores[j][k]
 }
 if(outside>Math.floor(.12*eligible))continue;
 paths.push({a,x,z,score});peak=Math.max(score,peak)
 }}
 if(!paths.length)return discardProjection("No plausible track in the available atlas. Check the entry, pitch and tilt.");
 let mass=0,mean={a:0,z:0,x:0};
 for(const p of paths){
 p.mass=Math.exp(p.score-peak);mass+=p.mass;
 for(const key of ["a","z","x"])mean[key]+=p[key]*p.mass
 }
 for(const key of ["a","z","x"])mean[key]/=mass;
 // Show the sampled path nearest the weighted center to avoid isolated grid spikes.
 let best=null,dist=Infinity;
 for(const p of paths){
 const e=(mean.a-p.a)**2+(mean.z-p.z)**2+(mean.x-p.x)**2;
 if(e<dist){dist=e;best=p}
 }
 const height=Math.min(7000,Math.max(4275,best.z+span*v.z+620));
 projection={best,v,known,paths:paths.filter(p=>p.mass>.002),nominal,depth,span,
    cor:sliceThroughTrack(true,best,v,height,span),side:sliceThroughTrack(false,best,v,height,span)};
 drawMaps()
}
function drawMaps(){
 if(!projection||!$("anatomy").open||row>=n)return;
 const {best,v,paths,cor,side,depth,span,known,nominal}=projection;
 const picked=pointAt(best,v,depth[row]);
 const ap=((atlas.bregma[0]-picked.a)/1000).toFixed(2),ml=((picked.x-atlas.bregma[2])/1000).toFixed(2);
 $("position").textContent="Contact "+s.channels[row]+" · CCF depth ≈ "+(25*Math.round(picked.z/25))+" µm";
 const k=voxel(picked.a,picked.z,picked.x);
 const what=k===16?"Outside volume":name(s.classes[k]);
 $("bands").innerHTML="<span>AP / ML</span><b>"+ap+" / "+ml+" mm</b><span>Atlas at contact</span><b></b>";
 $("bands").lastChild.textContent=what;
 $("condition").textContent=(known?"Uses supplied row depth. ":"Row depth unknown. ")+
      (s.bad[row]?"Selected contact is masked. ":k===16||s.layers[row]!==s.classes[k]?"Atlas and signal disagree here. ":"")+
      "Errors of several hundred µm are possible.";
 for(const kind of ["coronal","sagittal"]){
 const front=kind==="coronal",data=front?cor:side,cv=$(kind),c=cv.getContext("2d"),w=cv.clientWidth,h=cv.clientHeight;
 if(w<15||h<15)continue;
 const ratio=window.devicePixelRatio||1;cv.width=w*ratio;cv.height=h*ratio;c.scale(ratio,ratio);
 const px=Math.min((w-8)/data.w,(h-23)/data.h),unit=px/atlas.um;
 const left=(w-data.w*px)/2,top=15+(h-20-data.h*px)/2;
 const x=p=>left+.5*px+unit*((front?p.x:p.a)-data.base),y=p=>top+.5*px+unit*p.z;
 c.drawImage(data.view,left,top,data.w*px,data.h*px);
 c.fillStyle="#b5d7da";c.font="12px Segoe UI,sans-serif";
 c.fillText((front?"AP "+ap:"ML "+ml)+" mm"+(Math.abs(front?v.a:v.x)>.001?" · oblique":""),left+3,13);
 function line(p){const end=pointAt(p,v,span);c.beginPath();c.moveTo(x(p),y(p));c.lineTo(x(end),y(end));c.stroke()}
 c.save();c.beginPath();c.rect(left,top,data.w*px,data.h*px);c.clip();
 c.globalCompositeOperation="screen";c.lineCap="round";
 const haze=new Map();
 for(const p of paths){const key=Math.round(x(p)*10)+":"+Math.round(p.z);
 const other=haze.get(key);if(other)other.mass+=p.mass;else haze.set(key,{p,mass:p.mass})}
 let max=0;for(const a of haze.values())max=Math.max(max,a.mass);
 for(const {p,mass} of haze.values()){c.strokeStyle="rgba(91,208,255,"+(.044*mass/max)+")";c.lineWidth=px*5;line(p)}
 c.restore();
 if(known){c.save();c.strokeStyle="#91baca";c.setLineDash([4,4]);c.lineWidth=1.35;line(nominal);c.restore()}
 c.shadowColor="#001728";c.shadowBlur=4;c.lineWidth=2.5;c.strokeStyle="#eefbff";line(best);
 c.shadowBlur=0;c.fillStyle="#f7fffe";
 for(let j=0;j<n;j+=Math.max(1,Math.floor(n/28))){
 const p=pointAt(best,v,depth[j]);c.fillRect(x(p)-3,y(p)-.5,6,1)
 }
 c.beginPath();c.arc(x(picked),y(picked),5.5,0,Math.PI*2);c.fillStyle="#f8d15b";c.fill();c.strokeStyle="#10263b";c.lineWidth=1.7;c.stroke();
 c.fillStyle="#f8faf9";c.fillRect(left+5,h-14,500*unit,2);c.font="11px Segoe UI,sans-serif";c.fillText("500 µm",left+5,h-19);
 cv.onpointerdown=e=>{const pos=((e.offsetY-top-.5*px)/unit-best.z)/v.z;let nearest=0;
 for(let i=1;i<n;i++)if(Math.abs(depth[i]-pos)<Math.abs(depth[nearest]-pos))nearest=i;
 select(nearest)}
 }}
function refreshAtlas(){
 pending++;projection=null;clearTimeout(mapTimer);
 mapTimer=setTimeout(()=>project().catch(err=>{console.error(err);discardProjection("Atlas unavailable. Open in a recent Edge or Chrome.")}),35)
}
$("anatomy").ontoggle=drawMaps;
for(const id of ["ml","ap","lastRow","tiltML","tiltAP"])$(id).oninput=refreshAtlas;
$("zeroTilt").onclick=()=>{$("tiltML").value=$("tiltAP").value="0";$("lastRow").value="";refreshAtlas()};
window.addEventListener("resize",drawMaps);
