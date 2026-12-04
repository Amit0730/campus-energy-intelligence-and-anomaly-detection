import * as THREE from "three";

type Finish = "brick" | "sandstone" | "render" | "concrete" | "glass" | "metal" | "dark" | "timber" | "roof";

// Small, seamless material samples shared across the campus, including offline.
function surfaceTexture(kind: "brick" | "sandstone" | "glass") {
  const n = 128;
  const rgba = new Uint8Array(n * n * 4);
  const hash = (x: number, y: number) => {
    const v = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453;
    return v - Math.floor(v);
  };
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const i = 4 * (y * n + x);
    let rgb: number[];
    if (kind === "glass") {
      const sky = y / n;
      const reflection = 7 * Math.sin(2 * Math.PI * (x / n + sky));
      rgb = [40 + 65 * sky + reflection, 65 + 72 * sky + reflection, 72 + 77 * sky + reflection];
    } else {
      const brick = kind === "brick";
      const rowHeight = brick ? 8 : 32;
      const row = Math.floor(y / rowHeight);
      const colWidth = brick ? 32 : 64;
      const u = (x + (row % 2) * colWidth / 2) % n;
      const joint = u % colWidth === 0 || y % rowHeight === 0;
      const tone = 20 * (hash(Math.floor(u / colWidth), row) - .5) + 10 * (hash(x,y) - .5);
      const base = joint ? (brick ? [157,130,106] : [151,141,119]) : brick ? [164,95,66] : [201,182,150];
      rgb = base.map(v => v + tone);
    }
    rgba.set([...rgb,255],i);
  }
  const texture = new THREE.DataTexture(rgba,n,n);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.magFilter = THREE.LinearFilter;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.generateMipmaps = true;
  texture.needsUpdate = true;
  return texture;
}

export function createCampusArchitecture() {
  const brick = surfaceTexture("brick"), sandstone = surfaceTexture("sandstone"), glass = surfaceTexture("glass");
  const geometry = new Map<string, THREE.BufferGeometry>();
  const coating = (color: string, roughness = .8, metalness = 0) =>
    new THREE.MeshStandardMaterial({color, roughness, metalness});
  const finishes: Record<Finish,THREE.MeshStandardMaterial> = {
    brick: new THREE.MeshStandardMaterial({map:brick,roughness:.96}),
    sandstone: new THREE.MeshStandardMaterial({map:sandstone,roughness:.9}),
    glass: new THREE.MeshStandardMaterial({map:glass,roughness:.23,metalness:.12}),
    render: coating("#e2d7bf"), concrete: coating("#afa998"),
    dark: coating("#354648"), metal: coating("#778886",.48,.22),
    timber: coating("#9d734d"), roof: coating("#748587",.56,.18),
  };
  const signs = new Map<string,THREE.MeshStandardMaterial>();
  const cube = new THREE.BoxGeometry();
  function boxGeometry(finish: Finish,w:number,h:number,d:number) {
    if (finish !== "brick" && finish !== "sandstone") return cube;
    const key = [w,h,d].join("/");
    if (!geometry.has(key)) {
      const box = new THREE.BoxGeometry();
      const uv = box.getAttribute("uv");
      // One repeated sample spans a fixed physical distance on every wall face.
      for(let i=0;i<uv.count;i++) {
        const face=Math.floor(i/4);
        uv.setXY(i,uv.getX(i)*(face<2?d:w)/1.8,uv.getY(i)*(face===2||face===3?d:h)/1.8);
      }
      geometry.set(key,box);
    }
    return geometry.get(key)!;
  }
  function model(group: THREE.Group, id: string) {
    function mesh(g:THREE.BufferGeometry, finish:Finish, x:number,y:number,z:number) {
      const part=new THREE.Mesh(g,finishes[finish]);
      part.position.set(x,y,z);
      part.castShadow=finish!=="glass";
      part.receiveShadow=true;
      group.add(part);
      return part;
    }
    function box(finish:Finish,x:number,y:number,z:number,w:number,h:number,d:number) {
      const part=mesh(boxGeometry(finish,w,h,d),finish,x,y,z);
      part.scale.set(w,h,d);
      return part;
    }
    // Extrude a closed roof cross-section along the width of a hall.
    function canopy(profile: number[][], x:number,y:number,z:number,w:number,finish:Finish) {
      const outline=new THREE.Shape();
      profile.forEach(([depth,height],i)=> i ? outline.lineTo(-depth,height) : outline.moveTo(-depth,height));
      outline.closePath();
      const g=new THREE.ExtrudeGeometry(outline,{depth:w,bevelEnabled:false});
      g.rotateY(Math.PI/2);
      geometry.set(g.uuid,g);
      return mesh(g,finish,x-w/2,y,z);
    }
    function parapet(x:number,y:number,z:number,w:number,d:number) {
      box("roof",x,y,z,w,.11,d);
      for(const sign of [-1,1]) {
        box("render",x,y+.10,z+sign*d/2,w+.1,.22,.08);
        box("render",x+sign*w/2,y+.10,z,.08,.22,d);
      }
    }
    // The glazing sits behind the outer piers. Slabs and sills cast a real reveal shadow.
    function wing(x:number,z:number,w:number,d:number,floors:number,bays:number,finish:Finish) {
      const storey=1.12, base=.22;
      const sides=Math.max(2,Math.round(bays*d/w));
      box("concrete",x,base/2,z,w+.18,base,d+.18);
      for(let level=0;level<floors;level++) {
        const y=base+storey*level;
        box("glass",x,y+.60,z,w-.2,.88,d-.2);
        box(finish,x,y+.19,z,w,.38,d);
        box("render",x,y+1.06,z,w+.12,.13,d+.12);
        for(const sign of [-1,1]) {
          for(let bay=0;bay<=bays;bay++) {
            const u=x+(bay/bays-.5)*(w-.19);
            box(finish,u,y+.71,z+sign*(d/2-.08),.19,.69,.19);
            if(bay<bays) box("dark",u+w/(2*bays),y+.69,z+sign*(d/2-.095),.036,.65,.035);
          }
          // Partially drawn blinds vary the occupied rooms along each elevation.
          for(let bay=0;bay<bays;bay++) {
            if((level*7+bay*3+(sign+1))%5>1) continue;
            const u=x+((bay+.5)/bays-.5)*w;
            const drop=(bay+level)%2===0 ? .29 : .17;
            box("timber",u,y+.99-drop/2,z+sign*(d/2-.086),w/bays-.24,drop,.025);
          }
          for(let bay=0;bay<=sides;bay++)
            box(finish,x+sign*(w/2-.075),y+.71,z+(bay/sides-.5)*(d-.18),.18,.69,.18);
        }
      }
      const top=base+floors*storey;
      parapet(x,top,z,w,d);
      return top;
    }
    function entry(x:number,z:number,width:number) {
      box("dark",x,.79,z,width,1.18,.12);
      box("glass",x,.78,z+.075,width-.13,1.04,.04);
      box("metal",x,.78,z+.11,.055,1.06,.06);
      for(let n=0;n<3;n++) box("concrete",x,.05+n*.065,z+.64-n*.19,width+.52+n*.02,.1+n*.055,.26);
    }
    // Physical fascia signs remain attached to the facade when the camera orbits.
    function sign(text:string,x:number,y:number,z:number,width:number) {
      const height=width*.15;
      box("dark",x,y,z,width+.06,height+.05,.085);
      if(!signs.has(text)) {
        const canvas=document.createElement("canvas");
        canvas.width=512; canvas.height=76;
        const ctx=canvas.getContext("2d");
        if(!ctx) return;
        ctx.fillStyle="#28473f";ctx.fillRect(0,0,512,76);
        ctx.fillStyle="#fff7df";ctx.font="600 45px Arial, sans-serif";
        ctx.textAlign="center";ctx.textBaseline="middle";
        ctx.fillText(text,256,40,480);
        const map=new THREE.CanvasTexture(canvas);
        map.colorSpace=THREE.SRGBColorSpace;
        signs.set(text,new THREE.MeshStandardMaterial({map,roughness:.88}));
      }
      if(!geometry.has("sign")) geometry.set("sign",new THREE.PlaneGeometry());
      const face=new THREE.Mesh(geometry.get("sign"),signs.get(text));
      face.scale.set(width,height,1);
      face.position.set(x,y,z+.046);
      group.add(face);
    }
    if(id.includes("Hostel")) {
      const hand=id.includes("Girls")?-1:1;
      const top=wing(-hand*.55,-.35,5.05,2.8,5,6,"brick");
      wing(hand*2.6,-.92,1.55,3.8,4,2,"sandstone");
      for(let floor=1;floor<5;floor++) {
        const y=.22+floor*1.12;
        for(const center of [-1.82,.69]) {
          const x=center-hand*.22;
          box("concrete",x,y,1.28,1.92,.13,.71);
          box("brick",x,y+.23,1.6,1.92,.34,.11);
          box("metal",x,y+.49,1.6,1.97,.05,.06);
          for(const side of [-1,1]) box("metal",x+side*.91,y+.29,1.6,.045,.4,.05);
        }
      }
      box("brick",hand*1.54,3,-.8,.74,5.8,2.9);
      box("render",hand*1.54,top+.34,-.8,1,.18,3.1);
      for(let floor=1;floor<5;floor+=2) {
        const y=.65+floor*1.12, x=hand*2.62;
        box("metal",x,y,.64,.54,.31,.24);
        for(let louvre=0;louvre<3;louvre++)
          box("dark",x,y-.08+.08*louvre,.77,.38,.025,.02);
      }
      entry(-hand*.5,1.1,1.05);
      sign(id.includes("Girls")?"GIRLS HOSTEL":"BOYS HOSTEL",hand*1.54,2.9,.7,1.2);
    } else if(id.includes("Library")) {
      for(const sign of [-1,1]) wing(sign*2.45,-.68,2.63,3.65,3,3,"sandstone");
      wing(0,-1.18,2.45,3.15,4,2,"render");
      box("glass",0,2.08,1.02,2.62,3.7,1.42);
      for(const x of [-1.26,-.63,0,.63,1.26]) box("metal",x,2.1,1.75,.055,3.71,.085);
      for(const y of [1.42,2.55,3.68]) box("metal",0,y,1.75,2.6,.055,.085);
      box("sandstone",0,3.96,1.32,3.28,.38,1.72);
      for(const x of [-1.52,1.52]) box("sandstone",x,2.05,1.95,.28,3.7,.52);
      box("roof",0,1.66,2.03,2.6,.10,1.32);
      entry(0,1.78,1.57);
      sign("CENTRAL LIBRARY",0,3.96,2.2,2.38);
    } else if(id.includes("Auditorium")) {
      box("brick",0,1.57,-.5,6.32,2.72,3.7);
      const arch = Array.from({length:21},(_,i)=>{const t=i/20;return [-2+4*t, .84*Math.sin(Math.PI*t)];});
      canopy([[-2,-.18],...arch,[2,-.18]],0,3.08,-.5,6.65,"roof");
      for(const x of [-2.7,-1.35,0,1.35,2.7])
        canopy([...arch,...[...arch].reverse().map(([z,y])=>[z,y-.065])],x,3.12,-.5,.055,"metal");
      wing(0,1.84,5.72,1.1,1,6,"render");
      box("roof",0,1.64,2.42,6.68,.15,1.22);
      for(const x of [-2.9,2.9]) box("metal",x,.86,2.85,.095,1.52,.095);
      entry(0,2.41,1.68);
      sign("AUDITORIUM",0,1.72,2.99,2.05);
    } else if(id.includes("Dining")) {
      wing(0,-.2,6.48,3.75,1,7,"brick");
      for(let bay=0;bay<3;bay++) {
        const z=-2.09+bay*1.25;
        box("glass",0,1.64,z,6.44,.57,.075);
        canopy([[0,.6],[1.27,.08],[1.27,-.04],[0,.46]],0,1.38,z,6.64,"roof");
      }
      box("timber",0,1.57,2.2,6.7,.12,1.15);
      for(const x of [-3,-1,1,3]) box("metal",x,.86,2.64,.08,1.45,.08);
      entry(0,1.7,1.26);
      sign("DINING HALL",0,1.62,2.79,1.84);
      // Terrace seating leaves an open aisle to the main doors.
      for(const x of [-2.1,2.1]) {
        box("concrete",x,.04,3,2,.08,1.52);
        box("timber",x,.48,3,1.28,.09,.46);
        for(const end of [-.47,.47]) box("metal",x+end,.26,3,.08,.4,.66);
        for(const side of [-1,1]) box("timber",x,.26,3+side*.39,1.25,.085,.19);
      }
    } else if(id.includes("Data")) {
      const top=wing(0,0,6.25,3.8,2,5,"sandstone");
      box("metal",-1.41,1.66,1.96,2.78,2.45,.18);
      for(let i=0;i<10;i++) box("dark",-1.41,.62+i*.22,2.09,2.62,.07,.12);
      if(!geometry.has("fan")) geometry.set("fan",new THREE.CylinderGeometry(.33,.33,.09,16));
      for(const x of [-2,0,2]) {
        box("metal",x,top+.37,-.2,1.35,.58,1.88);
        for(const z of [-.63,.2]) mesh(geometry.get("fan")!,"dark",x,top+.7,z);
      }
      entry(1.12,1.98,1.1);
      sign("RESEARCH CENTRE",1.15,1.58,1.98,1.62);
    } else if(id.includes("Sports")) {
      box("brick",0,.66,-2.52,7.6,.90,1.24);
      for(let row=0;row<4;row++) box("concrete",0,.38+row*.22,-1.86-row*.3,7.72,.24,.34);
      for(const x of [-3.4,-1.15,1.15,3.4]) box("metal",x,1.62,-3,.10,2.96,.10);
      sign("SPORTS COMPLEX",0,3.34,-1.4,2.04);
      canopy([[-.12,.16],[1.6,.46],[1.6,.36],[-.12,-.02]],0,3,-3,8.02,"roof");
    } else {
      const top=wing(-.35,0,6.45,3.16,3,6,"brick");
      wing(2.58,-1.26,1.74,2.8,4,2,"sandstone");
      for(const x of [-3,-2,-1,0,1,2])
        box("sandstone",x,1.98,1.75,.15,3.52,.52);
      for(const x of [-1.98,.44])
        for(const z of [-.76,.27]) {
          const panel=box("dark",x,top+.23,z,2.08,.09,.79);
          panel.rotation.x=.15;
          // Raised aluminium frames and busbars catch daylight across the tilted array.
          for(const dx of [-1.02,-.51,0,.51,1.02]) {
            const rib=box("metal",x+dx,top+.282,z,.018,.014,.78);
            rib.rotation.x=panel.rotation.x;
          }
          for(const dz of [-.38,0,.38])
            box("metal",x,top+.282-Math.sin(.15)*dz,z+Math.cos(.15)*dz,2.08,.016,.016);
        }
      entry(-.55,1.65,1.28);
      box("concrete",-.55,1.61,2,2.12,.12,1.03);
      sign("ACADEMIC BLOCK 1",-.55,1.72,2.52,2.02);
    }
  }
  return {model,dispose() {
    for(const sign of signs.values()) {sign.map?.dispose();sign.dispose();}
    cube.dispose();
    geometry.forEach(g=>g.dispose());
    Object.values(finishes).forEach(m=>m.dispose());
    for(const map of [brick,sandstone,glass]) map.dispose();
  }};
}
