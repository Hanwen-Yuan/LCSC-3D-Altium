(() => {
  "use strict";

  const canvas = document.getElementById("viewerCanvas");
  const viewport = document.getElementById("viewport");
  const empty = document.getElementById("viewerEmpty");
  const loading = document.getElementById("viewerLoading");
  const errorBox = document.getElementById("viewerError");
  const geometryBadge = document.getElementById("geometryBadge");
  const modelStats = document.getElementById("modelStats");
  const navigationHint = document.getElementById("navigationHint");
  const fitButton = document.getElementById("fitView");
  const wireButton = document.getElementById("wireframeToggle");
  const rotateButton = document.getElementById("rotateToggle");

  let scene, camera, renderer, controls, modelGroup, grid;
  let currentWorker = null;
  let loadSequence = 0;
  let modelReady = false;
  let wireframe = false;
  let triangleTotal = 0;

  // Right drag belongs exclusively to OrbitControls panning in this application.
  viewport.addEventListener("contextmenu", event => {
    event.preventDefault();
    event.stopPropagation();
  }, true);
  viewport.addEventListener("auxclick", event => {
    if (event.button === 2) event.preventDefault();
  }, true);

  function init() {
    try {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.setClearColor(0x000000, 0);
      renderer.outputEncoding = THREE.sRGBEncoding;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.08;

      scene = new THREE.Scene();
      camera = new THREE.PerspectiveCamera(38, 1, 0.01, 10000);
      camera.up.set(0, 0, 1);
      camera.position.set(100, -140, 110);

      controls = new THREE.OrbitControls(camera, canvas);
      controls.enableDamping = true;
      controls.dampingFactor = 0.075;
      controls.rotateSpeed = 0.72;
      controls.panSpeed = 0.8;
      controls.zoomSpeed = 0.85;
      controls.autoRotateSpeed = 1.15;
      controls.target.set(0, 0, 0);

      const hemisphere = new THREE.HemisphereLight(0xffffff, 0x7d879a, 1.05);
      scene.add(hemisphere);
      const key = new THREE.DirectionalLight(0xffffff, 1.15);
      key.position.set(90, -110, 180);
      scene.add(key);
      const fill = new THREE.DirectionalLight(0xdde6ff, 0.65);
      fill.position.set(-120, -20, 70);
      scene.add(fill);
      const rim = new THREE.DirectionalLight(0xffffff, 0.55);
      rim.position.set(30, 140, 100);
      scene.add(rim);

      modelGroup = new THREE.Group();
      scene.add(modelGroup);
      resize();
      new ResizeObserver(resize).observe(viewport);
      renderer.setAnimationLoop(() => {
        controls.update();
        renderer.render(scene, camera);
      });
    } catch (error) {
      showError("当前电脑无法初始化 WebGL 图形加速。请更新显卡驱动或在 Edge 设置中启用硬件加速。\n" + error.message);
    }
  }

  function resize() {
    if (!renderer || !camera) return;
    const width = Math.max(viewport.clientWidth, 1);
    const height = Math.max(viewport.clientHeight, 1);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
  }

  function disposeModel() {
    if (!modelGroup) return;
    for (const child of [...modelGroup.children]) {
      modelGroup.remove(child);
      if (child.geometry) child.geometry.dispose();
      if (child.material) {
        const materials = Array.isArray(child.material) ? child.material : [child.material];
        materials.forEach(material => material.dispose());
      }
    }
    if (grid) {
      scene.remove(grid);
      grid.geometry.dispose();
      grid.material.dispose();
      grid = null;
    }
    modelReady = false;
    triangleTotal = 0;
  }

  function setLoading(active, title, detail) {
    loading.hidden = !active;
    if (title) document.getElementById("loadingTitle").textContent = title;
    if (detail) document.getElementById("loadingDetail").textContent = detail;
  }

  function setModelUi(ready) {
    modelReady = ready;
    fitButton.disabled = !ready;
    wireButton.disabled = !ready;
    rotateButton.disabled = !ready;
    geometryBadge.hidden = !ready;
    modelStats.hidden = !ready;
    navigationHint.hidden = !ready;
  }

  function showError(message) {
    empty.hidden = true;
    setLoading(false);
    errorBox.hidden = false;
    document.getElementById("viewerErrorMessage").textContent = message;
    setModelUi(false);
  }

  function clear() {
    loadSequence += 1;
    if (currentWorker) {
      currentWorker.terminate();
      currentWorker = null;
    }
    disposeModel();
    setLoading(false);
    errorBox.hidden = true;
    empty.hidden = false;
    setModelUi(false);
  }

  function addGround(box, maxDimension) {
    if (grid) {
      scene.remove(grid);
      grid.geometry.dispose();
      grid.material.dispose();
    }
    grid = new THREE.GridHelper(maxDimension * 5, 40, 0x9aa7ba, 0xb8c2d1);
    grid.rotation.x = Math.PI / 2;
    const center = box.getCenter(new THREE.Vector3());
    grid.position.set(center.x, center.y, box.min.z - maxDimension * 0.015);
    grid.material.transparent = true;
    grid.material.opacity = 0.22;
    grid.material.depthWrite = false;
    scene.add(grid);
  }

  function fitView() {
    if (!modelReady || !modelGroup || !modelGroup.children.length) return;
    const box = new THREE.Box3().setFromObject(modelGroup);
    if (box.isEmpty()) return;
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    const maxDimension = Math.max(size.x, size.y, size.z, 0.001);
    const verticalFov = THREE.MathUtils.degToRad(camera.fov);
    const horizontalFov = 2 * Math.atan(Math.tan(verticalFov / 2) * camera.aspect);
    const limitingFov = Math.min(verticalFov, horizontalFov);
    const distance = (maxDimension / (2 * Math.tan(limitingFov / 2))) * 1.3;
    const direction = new THREE.Vector3(1, -1.45, 1.05).normalize();
    camera.position.copy(center).addScaledVector(direction, distance);
    camera.near = Math.max(distance / 1000, 0.0001);
    camera.far = Math.max(distance * 100, 1000);
    camera.updateProjectionMatrix();
    controls.target.copy(center);
    controls.minDistance = distance * 0.08;
    controls.maxDistance = distance * 12;
    controls.update();
  }

  function buildModel(result) {
    if (!result || !result.success || !Array.isArray(result.meshes) || !result.meshes.length) {
      throw new Error("STEP 中没有可显示的实体网格。");
    }
    disposeModel();
    let triangles = 0;
    for (const meshData of result.meshes) {
      if (!meshData.attributes || !meshData.attributes.position || !meshData.attributes.position.array) continue;
      const geometry = new THREE.BufferGeometry();
      const positions = new Float32Array(meshData.attributes.position.array);
      geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
      if (meshData.attributes.normal && meshData.attributes.normal.array) {
        geometry.setAttribute("normal", new THREE.BufferAttribute(new Float32Array(meshData.attributes.normal.array), 3));
      } else {
        geometry.computeVertexNormals();
      }
      if (meshData.index && meshData.index.array) {
        const indices = new Uint32Array(meshData.index.array);
        geometry.setIndex(new THREE.BufferAttribute(indices, 1));
        triangles += indices.length / 3;
      } else {
        triangles += positions.length / 9;
      }
      geometry.computeBoundingBox();
      geometry.computeBoundingSphere();
      const color = Array.isArray(meshData.color) && meshData.color.length >= 3
        ? new THREE.Color(meshData.color[0], meshData.color[1], meshData.color[2])
        : new THREE.Color(0x91a5bd);
      const material = new THREE.MeshStandardMaterial({
        color,
        metalness: 0.28,
        roughness: 0.46,
        side: THREE.DoubleSide,
        wireframe
      });
      const mesh = new THREE.Mesh(geometry, material);
      mesh.name = meshData.name || "STEP entity";
      modelGroup.add(mesh);
    }
    if (!modelGroup.children.length) throw new Error("STEP 网格数据为空。");
    triangleTotal = Math.round(triangles);
    const box = new THREE.Box3().setFromObject(modelGroup);
    const size = box.getSize(new THREE.Vector3());
    const maxDimension = Math.max(size.x, size.y, size.z, 0.001);
    addGround(box, maxDimension);
    document.getElementById("meshCount").textContent = `${modelGroup.children.length} 个实体网格`;
    document.getElementById("triangleCount").textContent = `${triangleTotal.toLocaleString()} 个三角面`;
    empty.hidden = true;
    errorBox.hidden = true;
    setModelUi(true);
    fitView();
  }

  async function loadStep(url) {
    if (!renderer) return;
    const sequence = ++loadSequence;
    if (currentWorker) currentWorker.terminate();
    currentWorker = null;
    disposeModel();
    errorBox.hidden = true;
    empty.hidden = true;
    setModelUi(false);
    setLoading(true, "正在读取 STEP 文件", "从本机导出目录加载模型……");
    try {
      const response = await fetch(url, { cache: "no-store" });
      const data = await response.arrayBuffer();
      if (!response.ok) {
        let message = `模型读取失败 (${response.status})`;
        try { message = JSON.parse(new TextDecoder().decode(data)).error || message; } catch (_) { /* no-op */ }
        throw new Error(message);
      }
      if (sequence !== loadSequence) return;
      setLoading(true, "正在解析 STEP 几何", "OpenCascade 正在生成高精度预览网格……");
      const result = await parseStep(data, sequence);
      if (sequence !== loadSequence) return;
      buildModel(result);
      setLoading(false);
    } catch (error) {
      if (sequence !== loadSequence) return;
      setLoading(false);
      showError(error.message || String(error));
      throw error;
    }
  }

  function parseStep(data, sequence) {
    return new Promise((resolve, reject) => {
      const worker = new Worker("vendor/occt-import-js-worker.js");
      currentWorker = worker;
      const timeout = setTimeout(() => {
        worker.terminate();
        if (sequence === loadSequence) reject(new Error("STEP 解析超时，请重试。"));
      }, 90000);
      worker.onmessage = event => {
        clearTimeout(timeout);
        worker.terminate();
        if (currentWorker === worker) currentWorker = null;
        resolve(event.data);
      };
      worker.onerror = event => {
        clearTimeout(timeout);
        worker.terminate();
        if (currentWorker === worker) currentWorker = null;
        reject(new Error(event.message || "OpenCascade 工作线程启动失败。"));
      };
      worker.postMessage({
        format: "step",
        buffer: new Uint8Array(data),
        params: null
      });
    });
  }

  function toggleWireframe() {
    if (!modelReady) return false;
    wireframe = !wireframe;
    modelGroup.traverse(object => {
      if (object.material) object.material.wireframe = wireframe;
    });
    wireButton.classList.toggle("active", wireframe);
    return wireframe;
  }

  function toggleRotation() {
    if (!modelReady) return false;
    controls.autoRotate = !controls.autoRotate;
    rotateButton.classList.toggle("active", controls.autoRotate);
    return controls.autoRotate;
  }

  fitButton.addEventListener("click", fitView);
  wireButton.addEventListener("click", toggleWireframe);
  rotateButton.addEventListener("click", toggleRotation);
  init();

  window.StepViewer = { loadStep, clear, fitView, toggleWireframe, toggleRotation };
})();
