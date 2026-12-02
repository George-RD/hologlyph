/**
 * The dissolve gate: a discard front shared by every material on the rig.
 *
 * While a flight is under way the mesh must give up each patch of surface at
 * the instant the glyph that lives there launches, and take it back at the
 * instant it lands. The gate is one affine test on the fragment's rank,
 * `rank * a + b > 0`, evaluated in root space so it travels with the rig.
 * Docked it is `(0, 1)`, which keeps every fragment: the shipped head.
 */
import { Matrix4, Vector3, type Material, type Mesh, type Object3D } from 'three';
import type { NodeMaterial } from 'three/webgpu';
import { bool, dot, mx_cell_noise_float, positionWorld, uniform, vec4 } from 'three/tsl';
import { FLOW_RANK_JITTER } from './path';

/** Flake size of the front, as cells across the body's half extent. */
const FLAKES_PER_RADIUS = 26;

export class DissolveGate {
  readonly a = uniform(0);
  readonly b = uniform(1);
  /** World to root space. Written each frame from the pose the rig is drawn at. */
  readonly inverse = uniform(new Matrix4());
  readonly centre = uniform(new Vector3());
  readonly radius = uniform(1);
  readonly axis = uniform(new Vector3(0, 1, 0));

  private readonly gated = new Map<NodeMaterial, NodeMaterial['maskNode']>();
  /** Meshes drawn with plain materials, which cannot take the gate. */
  private readonly rigid: Array<{ mesh: Mesh; visible: boolean }> = [];
  private rigidHidden = false;

  private keep(): NonNullable<NodeMaterial['maskNode']> {
    const local = this.inverse.mul(vec4(positionWorld, 1)).xyz;
    const along = dot(local.sub(this.centre), this.axis);
    const base = along.div(this.radius.max(1e-6)).mul(0.5).add(0.5).clamp(0, 1);
    const frequency = this.radius.max(1e-6).reciprocal().mul(FLAKES_PER_RADIUS);
    const cells = local.mul(frequency);
    const noise = mx_cell_noise_float(cells).mul(0.6).add(mx_cell_noise_float(cells.mul(3.1)).mul(0.4));
    const rank = base.mul(1 - FLOW_RANK_JITTER).add(noise.clamp(0, 1).mul(FLOW_RANK_JITTER));
    return rank.mul(this.a).add(this.b).greaterThan(0);
  }

  /** Gate every material under `root`. Idempotent per material. */
  attach(root: Object3D): void {
    root.traverse((object) => {
      const mesh = object as Mesh;
      if (!mesh.isMesh) return;
      const materials: Material[] = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      let plain = false;
      for (const material of materials) {
        if (!material) continue;
        const node = material as NodeMaterial;
        if (!node.isNodeMaterial) {
          plain = true;
          continue;
        }
        if (this.gated.has(node)) continue;
        const previous = node.maskNode;
        this.gated.set(node, previous);
        node.maskNode = previous ? bool(previous).and(this.keep()) : this.keep();
        node.needsUpdate = true;
      }
      if (plain) this.rigid.push({ mesh, visible: mesh.visible });
    });
  }

  /**
   * Plain-material trim cannot dissolve, so it is hidden for the length of a
   * flight. It is small (eye trim), and it sits behind the front as it goes.
   */
  setRigidHidden(hidden: boolean): void {
    if (hidden === this.rigidHidden) return;
    this.rigidHidden = hidden;
    for (const entry of this.rigid) {
      if (hidden) {
        entry.visible = entry.mesh.visible;
        entry.mesh.visible = false;
      } else {
        entry.mesh.visible = entry.visible;
      }
    }
  }

  /** Restore every material and mesh to how it was found. */
  detach(): void {
    this.setRigidHidden(false);
    for (const [material, previous] of this.gated) {
      material.maskNode = previous ?? null;
      material.needsUpdate = true;
    }
    this.gated.clear();
    this.rigid.length = 0;
  }
}
