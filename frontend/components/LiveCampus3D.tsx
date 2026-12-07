"use client";

import {AcademicRooms} from "./AcademicRooms";
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { Building, buildingName, number } from "@/lib/energy";
import { CampusPowerDiagram } from "./CampusPowerDiagram";

import { createCampusArchitecture } from "./campusArchitecture";

import { demandStatus, MeterSample } from "@/lib/liveDemand";

type Props = {
  initialBuilding?:string;
  buildings: Building[];
  readings: ReadonlyMap<string,MeterSample>;
  running: boolean;
};

function makeCampus(buildings: Building[]) {
  const scene = new THREE.Scene();
  // The page supplies the background. Only shadows are painted between campus features.
  const shadowMaterial = new THREE.ShadowMaterial({opacity:.22, depthWrite:false});
  const shadowGeometry = new THREE.PlaneGeometry(240,240);
  const shadows = new THREE.Mesh(shadowGeometry,shadowMaterial);
  shadows.rotation.x = -Math.PI/2;
  shadows.position.y = -.035;
  shadows.receiveShadow = true;
  shadows.renderOrder = -2;
  scene.add(shadows);
  const materials = new Map<string, THREE.MeshStandardMaterial>();
  function material(color: string) {
    if (!materials.has(color)) materials.set(color, new THREE.MeshStandardMaterial({color, roughness: .86}));
    return materials.get(color)!;
  }
  const cube = new THREE.BoxGeometry();
  const sphere = new THREE.SphereGeometry(1, 12, 10);
  const cylinder = new THREE.CylinderGeometry(1, 1, 1, 32);
  const canopy = new THREE.IcosahedronGeometry(1,2);
  const positions = canopy.getAttribute("position");
  const tones = new Float32Array(positions.count*3);
  for(let i=0;i<positions.count;i++) {
    const x=positions.getX(i), y=positions.getY(i), z=positions.getZ(i);
    const detail=Math.sin(19*x+7*y)*Math.cos(13*z-5*y);
    const r=1+.14*detail+.06*Math.sin(8*x-11*z);
    positions.setXYZ(i,x*r,y*r,z*r);
    const shade=.72+.16*y+.12*detail;
    tones.set([shade*.96,shade,shade*.92],i*3);
  }
  canopy.setAttribute("color",new THREE.BufferAttribute(tones,3));
  canopy.computeVertexNormals();
  const normals=canopy.getAttribute("normal");
  const radial=new THREE.Vector3(), normal=new THREE.Vector3();
  for(let i=0;i<normals.count;i++) {
    radial.fromBufferAttribute(positions,i).normalize();
    normal.fromBufferAttribute(normals,i).lerp(radial,.72).normalize();
    normals.setXYZ(i,normal.x,normal.y,normal.z);
  }
  function shape(parent: THREE.Object3D, geo: THREE.BufferGeometry, color: string,
    x: number, y: number, z: number, w: number, h: number, d: number) {
    const mesh = new THREE.Mesh(geo, material(color));
    mesh.position.set(x,y,z);
    mesh.scale.set(w,h,d);
    mesh.castShadow = h > .35;
    mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  }

  scene.add(new THREE.HemisphereLight(0xf1f7ff, 0xaaa58e, 1.45));
  const sun = new THREE.DirectionalLight(0xffeed6, 2.2);
  sun.position.set(-18,36,24);
  sun.castShadow=true;
  sun.shadow.mapSize.set(2048,2048);
  Object.assign(sun.shadow.camera,{left:-40,right:40,top:42,bottom:-42,near:.5,far:105});
  sun.shadow.camera.updateProjectionMatrix();
  sun.shadow.normalBias=.035;
  scene.add(sun);
  // Local x/z coordinates in an illustrative plan. Positive z faces the main gate.
  const sites: Record<string, [number, number, number]> = {
    Central_Library: [0, -12, 0],
    Academic_Block_1: [-12, 0, Math.PI / 2],
    Admin_Auditorium: [9, -1, -Math.PI / 2],
    Research_Data_Center: [-13, -14, 0],
    Hostel_Boys_Block: [20, -12, 0],
    Hostel_Girls_Block: [20, 1, Math.PI],
    Dining_Hall_Mess: [13, 13, -Math.PI / 2],
    Sports_Complex: [-16, 13, 0],
  };
  const extra = buildings.filter(b => !sites[b.building_id]);
  const extraRows = Math.ceil(extra.length / 4);
  const depth = 46 + extraRows * 10;
  const ground = Math.max(29, depth / 2);
  const tile = (color: string, x: number, z: number, w: number, d: number, y = .04) =>
    shape(scene, cube, color, x, y, z, w, .07, d);
  const tree = (x: number, z: number, size = 1) => {
    const turn=x*.92+z*.37;
    shape(scene,cylinder,"#735e49",x,size*.9,z,.14,size*1.8,.14);
    for(let branch=0;branch<4;branch++) {
      const angle=turn+branch*2.4, high=branch===3;
      const reach=high ? .12 : .52;
      const cx=x+Math.cos(angle)*size*reach, cz=z+Math.sin(angle)*size*reach;
      if(!high) {
        const start=new THREE.Vector3(x,size,z), end=new THREE.Vector3(cx,size*1.96,cz);
        const delta=end.clone().sub(start);
        const limb=shape(scene,cylinder,"#735e49",(x+cx)/2,size*1.48,(z+cz)/2,.075,delta.length(),.075);
        limb.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),delta.normalize());
      }
      const color=["#718c56","#849b64","#607f55","#98a969"][branch];
      const leaf=shape(scene,canopy,color,cx,size*(high?2.65:2),cz,size*.86,size*(high ? .88 : 1),size*.83);
      leaf.rotation.y=angle;
      leaf.material.vertexColors=true;
    }
  };
  // Dappled lawn and aggregate surfaces keep their grain when viewed close up.
  const surfaceMaps: THREE.DataTexture[]=[];
  function surfaceGrain(color:string,variation:number,repeat:number) {
    const size=64, pixels=new Uint8Array(size*size*4);
    let state=83;
    for(let i=0;i<pixels.length;i+=4) {
      state=(Math.imul(1664525,state)+1013904223)>>>0;
      const value=255-variation*(state/4294967296);
      pixels.set([value,value,value,255],i);
    }
    const tex=new THREE.DataTexture(pixels,size,size);
    tex.wrapS=tex.wrapT=THREE.RepeatWrapping;
    tex.repeat.set(repeat,repeat);
    tex.magFilter=THREE.LinearFilter;
    tex.minFilter=THREE.LinearMipmapLinearFilter;
    tex.generateMipmaps=true;
    tex.needsUpdate=true;
    material(color).map=tex;
    surfaceMaps.push(tex);
  }
  surfaceGrain("#a8b894",85,1);
  surfaceGrain("#838781",74,1);
  // Individual planted beds soften the site edge while leaving the page visible around it.
  const bedGeometries: THREE.ShapeGeometry[]=[];
  function meadow(x:number,z:number,w:number,d:number,seed:number) {
    const edge=Array.from({length:16},(_,i)=>{
      const a=i*Math.PI/8, r=1+.09*Math.cos(a*3+seed)+.035*Math.sin(a*5);
      return new THREE.Vector2(w*r*Math.cos(a)/2,d*r*Math.sin(a)/2);
    });
    const outline=new THREE.Shape();
    const start=edge[0].clone().lerp(edge[15],.5);
    outline.moveTo(start.x,start.y);
    edge.forEach((v,i)=>{
      const mid=v.clone().lerp(edge[(i+1)%16],.5);
      outline.quadraticCurveTo(v.x,v.y,mid.x,mid.y);
    });
    const geometry=new THREE.ShapeGeometry(outline);
    bedGeometries.push(geometry);
    const bed=new THREE.Mesh(geometry,material("#a8b894"));
    bed.rotation.x=-Math.PI/2;
    bed.position.set(x,-.012,z);
    bed.receiveShadow=true;
    scene.add(bed);
  }
  meadow(-13,-11,21,13,.4);
  meadow(18,-7,13,21,1.2);
  meadow(-15,11,19,9,2);
  meadow(12,10,13,10,3);
  meadow(-1,1,15,13,.8);
  // The arrival road follows the west perimeter and curves past the main gate.
  const roadPoints=[[-25,-16],[-25.4,-8],[-25.7,5],[-24,15],[-19,19],
    [-8,20],[0,20],[9,20],[18,19.7],[22,18],[23.6,12],[24.5,5]];
  const roadCurve=new THREE.CatmullRomCurve3(roadPoints.map(([x,z])=>new THREE.Vector3(x,.015,z)));
  const verts:number[]=[], uvs:number[]=[], indices:number[]=[];
  for(let i=0;i<=100;i++) {
    const t=i/100, center=roadCurve.getPointAt(t), dir=roadCurve.getTangentAt(t);
    for(const sign of [-1,1]) verts.push(center.x+dir.z*1.15*sign,center.y,center.z-dir.x*1.15*sign);
    uvs.push(0,t*35,1,t*35);
    if(i) {const j=i*2; indices.push(j-2,j,j-1,j,j+1,j-1);}
  }
  const roadGeometry=new THREE.BufferGeometry();
  roadGeometry.setAttribute("position",new THREE.Float32BufferAttribute(verts,3));
  roadGeometry.setAttribute("uv",new THREE.Float32BufferAttribute(uvs,2));
  roadGeometry.setIndex(indices);
  roadGeometry.computeVertexNormals();
  const roadMaterial=material("#838781");
  const road=new THREE.Mesh(roadGeometry,roadMaterial);
  road.receiveShadow=true;
  scene.add(road);
  for(let i=1;i<48;i++){
    const t=i/48,p=roadCurve.getPointAt(t), tangent=roadCurve.getTangentAt(t);
    if(Math.abs(p.x)<2.1 && p.z>18) continue;
    const stripe=tile("#ded8ba",p.x,p.z,.067,.97,.039);
    stripe.rotation.y=Math.atan2(tangent.x,tangent.z);
  }
  // Arrival bays connect the access road to the residence halls.
  tile("#838781",24.65,1.6,3.45,7.1,-.004);
  for(const z of [-1.65,.1,1.85,3.6])
    tile("#d7d8c9",25.46,z,1.6,.05,.041);
  for(const [index,z] of [-.8,2.73].entries()) {
    const paint=index===0?"#b7c1bf":"#647984";
    shape(scene,cube,paint,25.25,.25,z,1.38,.3,.64);
    shape(scene,cube,"#536365",25.15,.49,z,.76,.23,.55);
    shape(scene,cube,paint,25.15,.625,z,.67,.055,.53);
    for(const dx of [-.44,.43]) for(const dz of [-.31,.31]) {
      const wheel=shape(scene,cylinder,"#464944",25.25+dx,.16,z+dz,.15,.1,.15);
      wheel.rotation.x=Math.PI/2;
    }
  }
  for(let i=-3;i<=3;i++) tile("#f4eddb",i*.47,20,.24,2.5,.11);
  tile("#d3baa0",0,2,4,32);
  tile("#cfc1a5",0,-6.4,43,1.5);
  tile("#d2c2a6",0,7.3,42,1.4);
  // Walks continue to the entrance steps of each block.
  tile("#cfbea8",-8.6,.55,6.6,1.05);
  tile("#cfbea8",5.8,-1,3.3,1.12);
  tile("#cfbea8",-12,-10.4,1.2,6.7);
  tile("#cfbea8",19.7,-5.8,1.2,10.8);
  tile("#cfbea8",12.9,10.4,1.2,6.9);
  tile("#cfbea8",11.4,13,3.7,1.22);
  tile("#cfbea8",-16,9.5,1.22,4.8);
  for(const x of [-5.4,5.4]) tile("#ddcfb1",x,.25,1.1,14);
  tile("#d9c9a8",0,.3,16,1.35);
  for(const x of [-3.4,3.4]) for(const z of [-3,3.6])
    tile("#7e9d69",x,z,2.5,4.5,.09);
  // Fountain and stone seating mark the intersection of the quad paths.
  shape(scene,cylinder,"#e4ddc5",0,.23,.3,1.65,.37,1.65);
  shape(scene,cylinder,"#71aba8",0,.43,.3,1.38,.07,1.38);
  shape(scene,cylinder,"#c8c6ac",0,.68,.3,.27,.55,.27);
  shape(scene,cylinder,"#e6debf",0,.95,.3,.76,.12,.76);
  for(const x of [-3.2,3.2]) for(const z of [8.6,12.4,16.2]) {
    tree(x,z,1.05);
    shape(scene,cylinder,"#46574e",x*.72,1.0,z-.8,.065,1.9,.065);
    shape(scene,sphere,"#ffe7af",x*.72,2,z-.8,.18,.22,.18);
  }
  for(const x of [-1,1]) {
    shape(scene,cube,"#ad7050",x*3.35,1.75,17.6,.85,3.5,1);
    shape(scene,cube,"#d0b188",x*5.7,.65,17.6,4,.98,.5);
  }
  shape(scene,cube,"#f0d9b1",0,3.56,17.6,7.8,.65,1.05);
  for(const x of [-21,-17,-8,5,12,17,22]) tree(x,-16.8,.82);
  for(const [x,z] of [[-27,-12],[-27.6,-5],[-27.9,3],[-27,10],[-25.6,16]]) tree(x,z,1.12);
  for(const z of [-4.7,-2.5]) for(const x of [17,21]) tree(x,z,.78);
  for(const x of [-5.9,5.9]) for(const z of [-3,3.5]) {
    shape(scene,cube,"#946948",x,.38,z,.52,.15,1.4);
    for(const leg of [-.47,.47]) shape(scene,cube,"#545d53",x,.2,z+leg,.32,.34,.12);
  }
  // Pedestrians on the paths give the buildings and entrances a sense of scale.
  const pedestrians: [number,number,string][] = [
    [-1.1,14,"#a46449"],[.7,10.2,"#476a85"],[1.2,9.7,"#b09155"],
    [-5.4,-2,"#477c78"],[4,.4,"#9c705e"],[8.8,7.3,"#4d657d"],
    [-8,-6.4,"#737457"],[1.5,-8.3,"#896474"],[1.8,-9,"#537d75"]
  ];
  for(const [x,z,color] of pedestrians) {
    shape(scene,cube,"#45514c",x,.21,z,.19,.34,.16);
    shape(scene,cylinder,color,x,.49,z,.16,.34,.13);
    shape(scene,sphere,"#aa8065",x,.76,z,.12,.14,.12);
  }
  const stationX=-21, stationZ=-14;
  const station=new THREE.Group();
  station.position.set(stationX,0,stationZ);
  scene.add(station);
  shape(station,cube,"#c1bfab",0,.12,0,3.3,.24,4.1);
  shape(station,cube,"#476b60",0,.92,0,2.5,1.55,2.7);
  for(const x of [-.8,0,.8]) {
    shape(station,cylinder,"#c5a573",x,2,0,.14,.75,.14);
    shape(station,cylinder,"#667267",x,2.38,0,.25,.14,.25);
  }

  const architecture = createCampusArchitecture();
  const blocks = buildings.map((b,i) => {
    const spare = extra.indexOf(b);
    const [x,z,angle] = sites[b.building_id] ?? [-17+11*(spare%4),-24-10*Math.floor(spare/4),0];
    const group = new THREE.Group();
    group.position.set(x,0,z);
    group.rotation.y = angle;
    group.userData.block = b.building_id;
    scene.add(group);
    const box = (color: string,x: number,y: number,z: number,w: number,h: number,d: number) =>
      shape(group,cube,color,x,y,z,w,h,d);

    if (b.building_id === "Sports_Complex") {
      box("#bb765b",0,.023,0,6.7,.046,4.4);
      box("#5f9c62",0,.052,0,5.6,.025,3.3);
      box("#e6ead8",0,.077,0,.075,.02,3.25);
      group.scale.set(1.45,1,1.24);
      for(const side of [-1,1]) {
        box("#faf5dc",0,.085,side*1.5,5.42,.03,.045);
        box("#faf5dc",side*2.69,.085,0,.045,.03,3.04);
        for(const gz of [-.48,.48]) box("#f2efe0",side*2.72,.355,gz,.07,.55,.07);
        box("#f2efe0",side*2.72,.63,0,.07,.07,1.02);
      }
    }
    architecture.model(group, b.building_id);
    const laneZ = z > 7 ? 7.3 : z < -8 ? -18.5 : -6.4;
    const offset = .16 * ((i % 8) - 3.5);
    const points = [[stationX,stationZ],[-22.8+offset,stationZ],[-22.8+offset,laneZ+offset],[x,laneZ+offset],[x,z]];
    const route = new THREE.CurvePath<THREE.Vector3>();
    const lines: THREE.Mesh<THREE.BoxGeometry,THREE.MeshStandardMaterial>[] = [];
    const normalLine=material("#678f85"), selectedLine=material("#157e69");
    for(let j=1;j<points.length;j++) {
      const [ax,az]=points[j-1], [bx,bz]=points[j];
      const length=Math.hypot(bx-ax,bz-az);
      if(length<.001) continue;
      route.add(new THREE.LineCurve3(new THREE.Vector3(ax,.37,az),new THREE.Vector3(bx,.37,bz)));
      const segment=new THREE.Mesh(cube,normalLine);
      segment.position.set((ax+bx)/2,.17,(az+bz)/2);
      segment.rotation.y=Math.atan2(bx-ax,bz-az);
      segment.scale.set(.12,.075,length);
      scene.add(segment);
      lines.push(segment);
    }
    const pulse = shape(scene,sphere,"#ffd65c",0,.37,0,.26,.2,.26);
    return {id:b.building_id,group,lines,route,pulse,x,z,normalLine,selectedLine};
  });
  // Batch stationary architecture and landscaping while keeping picking by building.
  const dynamic = new Set<THREE.Object3D>(blocks.flatMap(b=>[...b.lines,b.pulse]));
  const batches: THREE.InstancedMesh[] = [];
  for(const parent of [scene,station,...blocks.map(b=>b.group)]) {
    const byAppearance = new Map<string, THREE.Mesh[]>();
    for(const child of parent.children) {
      if(!(child instanceof THREE.Mesh) || dynamic.has(child)) continue;
      const key=child.geometry.uuid+child.material.uuid;
      const items=byAppearance.get(key) ?? [];
      items.push(child);
      byAppearance.set(key,items);
    }
    for(const items of byAppearance.values()) {
      if(items.length<2) continue;
      const batch=new THREE.InstancedMesh(items[0].geometry,items[0].material,items.length);
      batch.castShadow=items.some(item=>item.castShadow);
      batch.receiveShadow=true;
      items.forEach((item,i)=>{item.updateMatrix();batch.setMatrixAt(i,item.matrix);parent.remove(item);});
      parent.add(batch);
      batches.push(batch);
    }
  }
  return { scene,blocks,ground,dispose() {
    sun.shadow.dispose();
    architecture.dispose();
    for(const batch of batches) batch.dispose();
    shadowMaterial.dispose();
    for(const map of surfaceMaps) map.dispose();
    for(const g of [cube,sphere,cylinder,canopy,shadowGeometry,roadGeometry,...bedGeometries]) g.dispose();
    for(const m of materials.values()) m.dispose();
  }};
}

export default function LiveCampus3D(props: Props) {
  const {buildings, readings, running}=props;
  const [selected,setSelected]=useState(props.initialBuilding??"");
  const [allLabels,setAllLabels]=useState(true);
  const [classrooms,showClassrooms]=useState(false);
  const [closeUp,setCloseUp]=useState(false);
  const [failed,setFailed]=useState(false);
  const host=useRef<HTMLDivElement>(null);
  const labels=useRef(new Map<string, HTMLButtonElement>());
  const leaders=useRef(new Map<string, SVGLineElement>());
  const cameraView=useRef<(top:boolean) => void>(()=>{});
  const focusBuilding=useRef<() => void>(()=>{});
  const active=selected || buildings[0]?.building_id || "";
  const current=useRef({readings,running,active,allLabels});
  useEffect(()=>{current.current={readings,running,active,allLabels};},[readings,running,active,allLabels]);
  useEffect(()=>{
    const root=host.current;
    if(!root || failed) return;
    let renderer: THREE.WebGLRenderer;
    try { renderer=new THREE.WebGLRenderer({antialias:true,alpha:true}); } catch { setFailed(true);return; }
    const {scene,blocks,ground,dispose}=makeCampus(buildings);
    renderer.setClearColor(0x000000,0);
    renderer.toneMapping=THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure=1.12;
    renderer.shadowMap.enabled=true;
    renderer.shadowMap.type=THREE.PCFSoftShadowMap;
    renderer.shadowMap.autoUpdate=false;
    renderer.shadowMap.needsUpdate=true;
    const canvas=renderer.domElement;
    canvas.setAttribute("aria-label","Interactive 3D model of simulated campus power distribution");
    root.appendChild(canvas);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio,2));
    const camera=new THREE.PerspectiveCamera(37,1,.1,450);
    const controls=new OrbitControls(camera,canvas);
    controls.enableDamping=true;controls.enablePan=false;
    controls.maxPolarAngle=Math.PI*.44;
    controls.minDistance=13;controls.maxDistance=ground*7;
    // Fit the projected campus to the available width and height, also in portrait.
    const cameraPoints=[
      [-27.6,3.4,-12],[-28.7,3.4,3],[-25.6,3.4,16],[-19,0,20.4],
      [0,0,21.5],[18,0,21],[23.7,0,18],[25.7,0,5],[22,3.5,-17.8],[-23,0,-17.8]
    ].map(([x,y,z])=>new THREE.Vector3(x,y,z));
    for(const block of blocks) {
      const box=new THREE.Box3().setFromObject(block.group);
      for(const x of [box.min.x,box.max.x]) for(const y of [box.min.y,box.max.y])
        for(const z of [box.min.z,box.max.z]) cameraPoints.push(new THREE.Vector3(x,y,z));
    }
    let preset:boolean|null=false;
    cameraView.current=(top)=>{
      setCloseUp(false);
      preset=top;
      const direction=(top ? new THREE.Vector3(0,1,.001) : new THREE.Vector3(.22,.67,1)).normalize();
      const right=new THREE.Vector3().crossVectors(camera.up,direction).normalize();
      const up=new THREE.Vector3().crossVectors(direction,right);
      const tanY=Math.tan(THREE.MathUtils.degToRad(camera.fov/2))*.90;
      const tanX=tanY*camera.aspect;
      // Each landmark constrains the four edges of the camera frustum. Fitting both
      // edges together keeps the perspective silhouette centred as the viewport changes.
      let left=Infinity,rightEdge=-Infinity,bottom=Infinity,upper=-Infinity;
      for(const p of cameraPoints) {
        const depth=p.dot(direction), x=p.dot(right), y=p.dot(up);
        left=Math.min(left,x-depth*tanX);
        rightEdge=Math.max(rightEdge,x+depth*tanX);
        bottom=Math.min(bottom,y-depth*tanY);
        upper=Math.max(upper,y+depth*tanY);
      }
      const distance=Math.max((rightEdge-left)/(2*tanX),(upper-bottom)/(2*tanY));
      controls.target.copy(right).multiplyScalar((rightEdge+left)/2)
        .addScaledVector(up,(upper+bottom)/2);
      camera.position.copy(controls.target).addScaledVector(direction,distance);
      controls.update();
    };
    const manualCamera=()=>{preset=null;};
    controls.addEventListener("start",manualCamera);
    focusBuilding.current=()=>{
      const block=blocks.find(b=>b.id===current.current.active);
      if(!block) return;
      setCloseUp(true);
      preset=null;
      const bounds=new THREE.Box3().setFromObject(block.group);
      bounds.getCenter(controls.target);
      const direction=new THREE.Vector3(.58,.43,1).applyQuaternion(block.group.quaternion).normalize();
      const distance=bounds.getBoundingSphere(new THREE.Sphere()).radius*2.95/Math.min(1,camera.aspect);
      camera.position.copy(controls.target).addScaledVector(direction,distance);
      controls.update();
    };
    function resize(){
      if(!root) return;
      const {clientWidth:w,clientHeight:h}=root;
      renderer.setSize(w,h);
      if(!w || !h) return;
      camera.aspect=w/h;camera.updateProjectionMatrix();
      if(preset!==null) cameraView.current(preset);
    }
    resize();
    const observer=new ResizeObserver(resize);observer.observe(root);
    const ray=new THREE.Raycaster(), down=new THREE.Vector2();
    const press=(e:PointerEvent)=>down.set(e.clientX,e.clientY);
    const pick=(e:PointerEvent)=>{
      if(Math.hypot(e.clientX-down.x,e.clientY-down.y)>5) return;
      const r=canvas.getBoundingClientRect();
      ray.setFromCamera(new THREE.Vector2(2*(e.clientX-r.left)/r.width-1,1-2*(e.clientY-r.top)/r.height),camera);
      let node:THREE.Object3D|null=ray.intersectObjects(blocks.map(b=>b.group),true)[0]?.object??null;
      while(node && !node.userData.block) node=node.parent;
      if(node) setSelected(node.userData.block);
    };
    const lost=()=>setFailed(true);
    canvas.addEventListener("pointerdown",press);canvas.addEventListener("pointerup",pick);
    canvas.addEventListener("webglcontextlost",lost);
    const motion=window.matchMedia("(prefers-reduced-motion: reduce)");
    const projected=new THREE.Vector3();
    const anchors=blocks.map(b=>new THREE.Vector3(b.x,new THREE.Box3().setFromObject(b.group).max.y+.45,b.z));
    const lastView=new THREE.Matrix4();
    const view=new THREE.Matrix4();
    let layoutDirty=true;
    const labelSizes=new ResizeObserver(()=>{layoutDirty=true;});
    labels.current.forEach(node=>labelSizes.observe(node));
    labelSizes.observe(root);
    let lastSelection="", lastAll=false;
    function placeLabels() {
      view.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
      const {active,allLabels}=current.current;
      if(!layoutDirty && lastView.equals(view) && active===lastSelection && allLabels===lastAll) return;
      lastView.copy(view);
      lastSelection=active;
      lastAll=allLabels;
      layoutDirty=false;
      const width=canvas.clientWidth,height=canvas.clientHeight;
      const placed: {left:number;top:number;right:number;bottom:number}[]=[];
      // Measure first, then position the nearest free callout. Leave the roof visible.
      const callouts=blocks.map((block,i)=>{
        const label=labels.current.get(block.id), line=leaders.current.get(block.id);
        projected.copy(anchors[i]).project(camera);
        return {label,line,id:block.id,x:(projected.x+1)*width/2,y:(1-projected.y)*height/2,
          onScreen:Math.abs(projected.x)<=1 && Math.abs(projected.y)<=1 && Math.abs(projected.z)<=1,
          w:label?.offsetWidth??0,h:label?.offsetHeight??0};
      }).sort((a,b)=>Number(b.id===active)-Number(a.id===active) || a.y-b.y);
      for(const {label,line,id,x,y,onScreen,w,h} of callouts) {
        if(!label || !line) continue;
        const visible=onScreen && (allLabels || id===active);
        label.style.visibility=visible?"visible":"hidden";
        line.style.visibility=label.style.visibility;
        if(!visible) continue;
        const gap=4, above=y-h-9;
        const xs=[x-w/2,x-w-8,x+8], ys=[above,y+8];
        for(const rect of placed) {
          xs.push(rect.left-w-gap,rect.right+gap);
          ys.push(rect.top-h-gap,rect.bottom+gap);
        }
        let best=Infinity,left=0,top=0;
        for(const cx of xs) for(const cy of ys) {
          const l=THREE.MathUtils.clamp(cx,2,Math.max(2,width-w-2));
          const t=THREE.MathUtils.clamp(cy,2,Math.max(2,height-h-2));
          const overlap=placed.reduce((area,r)=>area+
            Math.max(0,Math.min(l+w+gap,r.right)-Math.max(l-gap,r.left))*
            Math.max(0,Math.min(t+h+gap,r.bottom)-Math.max(t-gap,r.top)),0);
          const cost=overlap*100000+(l+w/2-x)**2+(t-above)**2;
          if(cost<best) {best=cost;left=l;top=t;}
        }
        placed.push({left,top,right:left+w,bottom:top+h});
        label.style.transform=`translate(${left}px,${top}px)`;
        line.setAttribute("x1",String(x));line.setAttribute("y1",String(y));
        line.setAttribute("x2",String(THREE.MathUtils.clamp(x,left,left+w)));
        line.setAttribute("y2",String(THREE.MathUtils.clamp(y,top,top+h)));
      }
    }
    let last=0,phase=0;
    renderer.setAnimationLoop((now:number)=>{
      const delta=now-last;
      if(delta<32) return;
      last=now;
      if(current.current.running && !motion.matches) phase=(phase+Math.min(delta,100)*.00034)%1;
      controls.update();
      camera.updateMatrixWorld();
      blocks.forEach((b,index)=>{
        const kw=current.current.readings.get(b.id)?.active_power_kw;
        const powered=typeof kw==="number" && kw>0;
        b.pulse.visible=powered;
        b.route.getPointAt((phase + index / blocks.length) % 1,b.pulse.position);
        const selected=b.id===current.current.active;
        for (const line of b.lines) {
          line.scale.x=powered ? Math.min(.42,.12+kw/400) : .09;
          line.material=selected ? b.selectedLine : b.normalLine;
        }
      });
      placeLabels();
      renderer.render(scene,camera);
    });
    return ()=>{
      renderer.setAnimationLoop(null);observer.disconnect();labelSizes.disconnect();controls.dispose();
      canvas.removeEventListener("pointerdown",press);canvas.removeEventListener("pointerup",pick);
      canvas.removeEventListener("webglcontextlost",lost);dispose();renderer.dispose();canvas.remove();
    };
  },[buildings,failed]);
  if(failed) return <CampusPowerDiagram {...props}/>;
  const meter=readings.get(active);
  const kw=meter?.active_power_kw;
  const loads=buildings.map(b=>readings.get(b.building_id)?.active_power_kw);
  const total=loads.every((v): v is number => typeof v==="number" && Number.isFinite(v) && v>=0)
    ? loads.reduce((sum,v)=>sum+v,0) : 0;
  const share=typeof kw==="number" && total>0 ? kw/total*100 : null;
  const value=(v?:number|null)=>typeof v==="number" && Number.isFinite(v) ? number(v,1) : "—";
  return <><div hidden={!classrooms}><AcademicRooms><div className="classroom-navigation"><button className="meter-toggle" onClick={()=>{showClassrooms(false);requestAnimationFrame(()=>focusBuilding.current());}}>Back to Academic Block 1</button><button className="meter-toggle" onClick={()=>{showClassrooms(false);requestAnimationFrame(()=>cameraView.current(false));}}>Back to campus view</button></div></AcademicRooms></div><div hidden={classrooms}><section className="campus-scene-section"><div className="panel-head"><div>
    <h2>Campus power distribution</h2><p>Illustrative university campus with simulated power flow. Drag to orbit or select a building to inspect its meter.</p>
  </div></div><div className="campus-workbench"><div className="campus-map-column">
    <div className="campus-toolbar"><div className="campus-view-switch" role="group" aria-label="Campus view controls"><button type="button" onClick={()=>cameraView.current(false)}>Full campus</button><button type="button" onClick={()=>cameraView.current(true)}>Top view</button><button type="button" aria-pressed={allLabels} onClick={()=>setAllLabels(v=>!v)}>Labels</button></div>
    <span className="power-flow-key"><i/> Power flow</span></div>
    <div className={"live-campus-stage"+(allLabels?" show-campus-labels":"")}><div ref={host} className="live-campus-canvas"/>
    <svg className="campus-label-leaders" aria-hidden="true">{buildings.map(b=>
      <line key={b.building_id} ref={line=>{if(line) leaders.current.set(b.building_id,line);else leaders.current.delete(b.building_id);}}/>
    )}</svg>
    {buildings.map(b=>{
      const load=readings.get(b.building_id)?.active_power_kw;
      return <button type="button" className="live-block-label" data-state={demandStatus(readings.get(b.building_id))} aria-pressed={b.building_id===active}
        key={b.building_id} ref={element=>{if(element) labels.current.set(b.building_id,element); else labels.current.delete(b.building_id);}}
        onClick={()=>setSelected(b.building_id)}>{buildingName(b.building_id)}<b>{typeof load==="number"?number(load,1)+" kW":"Awaiting meter"}</b></button>;
    })}
    </div>
    </div><aside className="block-inspector">
      <label htmlFor="inspected-block">Selected building</label>
      <select id="inspected-block" value={active} onChange={e=>setSelected(e.target.value)}>
        {buildings.map(b=><option key={b.building_id} value={b.building_id}>{buildingName(b.building_id)}</option>)}
      </select>
      <button type="button" className="inspect-building" onClick={()=>focusBuilding.current()}>View building up close</button>
      {closeUp && active==="Academic_Block_1" && <button className="inspect-building" onClick={()=>showClassrooms(true)}>Classroom view</button>}
      {closeUp && <button type="button" className="inspect-building" onClick={()=>cameraView.current(false)}>Back to full campus</button>}
      <dl><div className="inspector-demand"><dt>Power demand</dt><dd>{value(kw)} <small>kW</small></dd></div>
        {meter?.band && <><div><dt>Expected demand</dt><dd>{value(meter.band.expected)} kW</dd></div>
          <div><dt>80% expected range</dt><dd>{value(meter.band.lower)}–{value(meter.band.upper)} kW</dd></div></>}
        <div><dt>Supply voltage</dt><dd>{value(meter?.voltage_v)} V</dd></div>
        <div><dt>Current</dt><dd>{value(meter?.current_a)} A</dd></div></dl>
      {meter && <p className="meter-comparison" data-state={demandStatus(meter)}>{demandStatus(meter)??"Reference unavailable"}{meter.band && <small>Calendar forecast for {meter.timestamp.slice(11,16)} UTC. Range calibrated on held-out {meter.data_source==="replay_historical"?"replay history":"virtual-meter data"}.</small>}</p>}
      {share!==null && <div className="load-share"><span>Share of measured demand</span><b>{number(share,1)}%</b>
        <progress value={share} max={100} aria-label="Share of measured campus demand"/></div>}
      
      {active==="Admin_Auditorium" && <a href="#admissions-classrooms">Explore six Admissions classrooms</a>}
      <a href={`#meter-${active}`}>View meter reading <span aria-hidden="true">↓</span></a>
    </aside></div>
  </section></div></>;
}
