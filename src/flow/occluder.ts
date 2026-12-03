/**
 * The occluder: the rig's surface drawn to depth only, never to colour.
 *
 * A head made of loose glyphs is see-through: the far side shows between the
 * near glyphs, eyeballs show through closed lids, and the back of the mouth
 * shows through the lips. Fading glyphs by facing handles the far side; the
 * rest needs real occlusion. So while the head is docked, its own surface is
 * drawn into the depth buffer and nothing else. It is invisible, so there is
 * nothing to dissolve when the glyphs leave: it is simply switched off.
 *
 * The clones live in the scene, not under the rig, so the rig can stay hidden
 * wholesale. They share the rig's geometry, skeleton and morph influences, in
 * detached bind mode, which makes the bones alone decide where they are.
 */
import { Mesh, NoBlending, SkinnedMesh, type Object3D } from 'three';
import { MeshBasicNodeMaterial } from 'three/webgpu';

export class Occluder {
  private readonly material: MeshBasicNodeMaterial;
  private readonly clones: Array<{ clone: Mesh; original: Mesh }> = [];
  private disposed = false;

  constructor(parent: Object3D, meshes: readonly Mesh[]) {
    const material = new MeshBasicNodeMaterial();
    material.colorWrite = false;
    material.depthWrite = true;
    material.depthTest = true;
    material.blending = NoBlending;
    this.material = material;
    for (const original of meshes) {
      const skinned = original as SkinnedMesh;
      let clone: Mesh;
      if (skinned.isSkinnedMesh && skinned.skeleton) {
        const made = new SkinnedMesh(original.geometry, material);
        made.bindMode = 'detached';
        made.bind(skinned.skeleton, skinned.bindMatrix);
        // Detached: world = matrixWorld * bindMatrixInverse * skinned. Sitting
        // at the bind matrix cancels the inverse, leaving the bones in charge.
        made.matrixAutoUpdate = false;
        made.matrix.copy(skinned.bindMatrix);
        clone = made;
      } else {
        clone = new Mesh(original.geometry, material);
        clone.matrixAutoUpdate = false;
      }
      if (original.morphTargetDictionary) clone.morphTargetDictionary = original.morphTargetDictionary;
      if (original.morphTargetInfluences) clone.morphTargetInfluences = original.morphTargetInfluences;
      clone.name = 'hologlyph_flow_occluder';
      clone.frustumCulled = false;
      clone.renderOrder = 2;
      clone.visible = false;
      parent.add(clone);
      this.clones.push({ clone, original });
    }
  }

  /** Show or hide the occluder, keeping rigid parts welded to their originals. */
  set(visible: boolean): void {
    for (const { clone, original } of this.clones) {
      clone.visible = visible;
      if (visible && !(clone as SkinnedMesh).isSkinnedMesh) clone.matrix.copy(original.matrixWorld);
    }
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    for (const { clone } of this.clones) clone.removeFromParent();
    this.clones.length = 0;
    this.material.dispose();
  }
}
