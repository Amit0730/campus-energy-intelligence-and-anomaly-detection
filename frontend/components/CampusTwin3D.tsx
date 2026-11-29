"use client";

import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";

export interface TwinBuilding {
  building_id: string;
  name: string;
  building_type: string;
  zone_label: string;
  conceptual_geometry: {
    x: number;
    z: number;
    floors: number;
    width: number;
    depth: number;
    is_conceptual_layout: boolean;
  };
  metrics: {
    timestamp: string;
    data_origin: string;
    current_kw: number;
    predicted_kw: number;
    solar_kw: number;
    net_grid_kw: number;
    efficiency_score: number;
    equipment_health: number;
    active_incidents: number;
    operational_status: string;
    carbon_kg_hr: number;
    temperature_c: number;
    occupancy_rate: number;
  };
  equipment_dependencies: Array<{
    equipment_id: string;
    name: string;
    category: string;
    health_score: number;
    parent_equipment_id: string | null;
  }>;
}

interface LabelPos {
  building: TwinBuilding;
  left: number;
  top: number;
  visible: boolean;
}

export function CampusTwin3D({
  buildings,
  selectedId,
  onSelect,
}: {
  buildings: TwinBuilding[];
  selectedId: string | null;
  onSelect: (b: TwinBuilding) => void;
}) {
  const [heatmap, setHeatmap] = useState(false);
  const [webglError, setWebglError] = useState<string | null>(null);
  const [labels, setLabels] = useState<LabelPos[]>([]);

  const containerRef = useRef<HTMLDivElement | null>(null);
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch (err: any) {
      setWebglError(err?.message || "WebGL context unavailable in this browser.");
      return;
    }

    setWebglError(null);
    const width = container.clientWidth || 720;
    const height = container.clientHeight || 460;

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    renderer.domElement.style.display = "block";
    renderer.domElement.style.width = "100%";
    renderer.domElement.style.height = "100%";
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(46, width / height, 0.1, 300);
    camera.position.set(0, 32, 42);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.maxPolarAngle = Math.PI / 2.15;

    const ambient = new THREE.AmbientLight(0xffffff, 0.8);
    scene.add(ambient);

    const dirLight = new THREE.DirectionalLight(0xffffff, 1.05);
    dirLight.position.set(25, 40, 20);
    scene.add(dirLight);

    const grid = new THREE.GridHelper(75, 25, 0x15803d, 0xdce5de);
    grid.position.set(0, 0.01, 0);
    scene.add(grid);

    // Central Microgrid Substation + BESS Node
    const subGeom = new THREE.CylinderGeometry(1.4, 1.6, 2.2, 16);
    const subMat = new THREE.MeshStandardMaterial({
      color: 0x14532d,
      emissive: 0x15803d,
      emissiveIntensity: 0.35,
    });
    const substation = new THREE.Mesh(subGeom, subMat);
    substation.position.set(0, 1.1, 2);
    scene.add(substation);

    const clickableMeshes: Array<{ mesh: THREE.Mesh; building: TwinBuilding }> = [];
    const pulses: Array<{
      mesh: THREE.Mesh;
      start: THREE.Vector3;
      end: THREE.Vector3;
    }> = [];
    const anchorVectors: Array<{ building: TwinBuilding; pos: THREE.Vector3 }> = [];

    const disposables: Array<{ dispose: () => void }> = [subGeom, subMat];

    buildings.forEach((b) => {
      const bHeight = Math.max(2.5, b.conceptual_geometry.floors * 1.45);
      const w = b.conceptual_geometry.width * 0.65;
      const d = b.conceptual_geometry.depth * 0.65;
      const { x, z } = b.conceptual_geometry;

      const loadRatio = Math.min(1, b.metrics.current_kw / 260);
      const isSelected = selectedId === b.building_id;
      const statusColor =
        b.metrics.operational_status === "Critical"
          ? 0xdc2626
          : b.metrics.operational_status === "Watch"
          ? 0xd97706
          : 0x15803d;

      const heatColor =
        loadRatio > 0.72 ? 0xdc2626 : loadRatio > 0.42 ? 0xd97706 : 0x22c55e;
      const bodyColor = heatmap ? heatColor : isSelected ? 0x166534 : 0xe7f4ea;

      // Building mesh
      const boxGeom = new THREE.BoxGeometry(w, bHeight, d);
      const boxMat = new THREE.MeshStandardMaterial({
        color: bodyColor,
        roughness: 0.45,
        metalness: 0.08,
      });
      const box = new THREE.Mesh(boxGeom, boxMat);
      box.position.set(x, bHeight / 2, z);
      scene.add(box);
      clickableMeshes.push({ mesh: box, building: b });
      disposables.push(boxGeom, boxMat);

      // Rooftop Solar PV Array
      if (b.metrics.solar_kw > 0) {
        const pvGeom = new THREE.BoxGeometry(w * 0.78, 0.16, d * 0.72);
        const pvMat = new THREE.MeshStandardMaterial({
          color: 0x2563eb,
          emissive: 0x1d4ed8,
          emissiveIntensity: 0.22,
        });
        const pv = new THREE.Mesh(pvGeom, pvMat);
        pv.position.set(x, bHeight + 0.12, z);
        scene.add(pv);
        disposables.push(pvGeom, pvMat);
      }

      // Status / Incident Beacon
      const beaconGeom = new THREE.SphereGeometry(
        b.metrics.active_incidents > 0 ? 0.52 : 0.3,
        14,
        14
      );
      const beaconMat = new THREE.MeshStandardMaterial({
        color: statusColor,
        emissive: statusColor,
        emissiveIntensity: 0.85,
      });
      const beacon = new THREE.Mesh(beaconGeom, beaconMat);
      beacon.position.set(x, bHeight + 0.85, z);
      scene.add(beacon);
      disposables.push(beaconGeom, beaconMat);

      // Power feed line & animated pulse
      const start = new THREE.Vector3(0, 0.35, 2);
      const end = new THREE.Vector3(x, 0.35, z);
      const lineColor = b.metrics.solar_kw > b.metrics.current_kw * 0.4 ? 0xeab308 : 0x22c55e;

      const lineGeom = new THREE.BufferGeometry().setFromPoints([start, end]);
      const lineMat = new THREE.LineBasicMaterial({
        color: lineColor,
        transparent: true,
        opacity: 0.45,
      });
      const feedLine = new THREE.Line(lineGeom, lineMat);
      scene.add(feedLine);
      disposables.push(lineGeom, lineMat);

      const pulseGeom = new THREE.SphereGeometry(0.35, 10, 10);
      const pulseMat = new THREE.MeshStandardMaterial({
        color: lineColor,
        emissive: lineColor,
        emissiveIntensity: 1.1,
      });
      const pulseMesh = new THREE.Mesh(pulseGeom, pulseMat);
      scene.add(pulseMesh);
      pulses.push({ mesh: pulseMesh, start, end });
      disposables.push(pulseGeom, pulseMat);

      anchorVectors.push({
        building: b,
        pos: new THREE.Vector3(x, bHeight + 1.6, z),
      });
    });

    // Click raycasting
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();

    const handlePointerDown = (ev: MouseEvent) => {
      const rect = renderer!.domElement.getBoundingClientRect();
      pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(clickableMeshes.map((c) => c.mesh));
      if (hits.length > 0) {
        const hitObj = clickableMeshes.find((c) => c.mesh === hits[0].object);
        if (hitObj) onSelectRef.current(hitObj.building);
      }
    };
    renderer.domElement.addEventListener("click", handlePointerDown);

    // Resize handling
    const handleResize = () => {
      if (!container || !renderer) return;
      const w = container.clientWidth || 720;
      const h = container.clientHeight || 460;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    const resizeObs = new ResizeObserver(handleResize);
    resizeObs.observe(container);

    // Animation loop & projected labels (throttled ~10fps for React label overlay smoothness)
    let animId = 0;
    const clock = new THREE.Clock();
    let lastLabelSync = -1;

    const animate = () => {
      animId = requestAnimationFrame(animate);
      const elapsed = clock.getElapsedTime();
      const t = (elapsed * 0.45) % 1;

      pulses.forEach(({ mesh, start, end }) => {
        mesh.position.set(
          start.x + (end.x - start.x) * t,
          0.35,
          start.z + (end.z - start.z) * t
        );
      });

      controls.update();
      renderer!.render(scene, camera);

      if (elapsed - lastLabelSync > 0.1) {
        lastLabelSync = elapsed;
        const cw = container.clientWidth || 720;
        const ch = container.clientHeight || 460;
        const nextLabels: LabelPos[] = anchorVectors.map(({ building, pos }) => {
          const projected = pos.clone().project(camera);
          return {
            building,
            left: (projected.x * 0.5 + 0.5) * cw,
            top: (-(projected.y * 0.5) + 0.5) * ch,
            visible: projected.z < 1 && projected.z > -1,
          };
        });
        setLabels(nextLabels);
      }
    };
    animate();

    return () => {
      cancelAnimationFrame(animId);
      resizeObs.disconnect();
      renderer?.domElement.removeEventListener("click", handlePointerDown);
      controls.dispose();
      disposables.forEach((d) => d.dispose());
      renderer?.dispose();
    };
  }, [buildings, selectedId, heatmap]);

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <Badge intent="neutral" size="md">
          Conceptual Campus Layout · Drag to orbit · Scroll to zoom · Click building to inspect
        </Badge>
        <Button
          variant={heatmap ? "primary" : "outline"}
          size="sm"
          onClick={() => setHeatmap((h) => !h)}
        >
          {heatmap ? "Heatmap View: ON" : "Heatmap View: OFF"}
        </Button>
      </div>

      <div className="relative h-[460px] w-full rounded-md overflow-hidden border border-nx-border bg-gradient-to-b from-nx-surface-2 to-nx-surface-3 shadow-xs">
        {webglError ? (
          <div className="h-full flex flex-col items-center justify-center p-6 text-center space-y-2">
            <div className="text-sm font-semibold text-nx-text">3D WebGL Scene Fallback</div>
            <p className="text-xs text-nx-text-muted max-w-md">{webglError}</p>
          </div>
        ) : (
          <>
            <div ref={containerRef} className="w-full h-full" />
            {/* Projected 2D Building Labels */}
            <div className="pointer-events-none absolute inset-0 overflow-hidden">
              {labels.map(
                ({ building, left, top, visible }) =>
                  visible && (
                    <button
                      key={building.building_id}
                      type="button"
                      onClick={() => onSelect(building)}
                      style={{
                        left: `${left}px`,
                        top: `${top}px`,
                        transform: "translate(-50%, -100%)",
                      }}
                      className={`pointer-events-auto absolute px-2 py-0.5 rounded-xs text-[10px] font-semibold whitespace-nowrap shadow-sm border transition-colors ${
                        selectedId === building.building_id
                          ? "bg-green-700 text-white border-green-900"
                          : "bg-nx-surface/95 text-nx-text border-nx-border hover:border-nx-action"
                      }`}
                    >
                      {building.name} · {building.metrics.current_kw.toFixed(0)} kW
                    </button>
                  )
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
