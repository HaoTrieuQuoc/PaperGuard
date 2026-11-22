"""Blind hand labels (Claude) for rand2.txt: key -> sentence with markup. Keys not listed have no span. Writes rand2_done.txt."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = "rand2"
LAB = {
    "dev:1243": "While incorporating an external language model greatly improves [recall|METRIC], [MyVLM|MODEL] still outperforms the LLM-guided approach by [44%|VALUE] when using [BLIP-2|MODEL] and [30%|VALUE] for [LLaVA|MODEL].",
    "dev:1600": "For evaluation, we compare our [P2P-Bridge|MODEL] on well-established 3D object datasets depicting single objects and large-scale indoor scene datasets.",
    "dev:2457": "We [train|STAGE] this modified [BERT|MODEL] with our [CapGrasp|DATASET] following the same settings in [SemGrasp|MODEL].",
    "dev:3124": "When adopting naive W8A8 PTQ for [SDXL-turbo|MODEL], as shown in Fig. 16 and Tab. 3, the generated quality degrades, and the content changes significantly.",
    "dev:5922": "Moreover, image quality degraded with more [training iterations|HPARAM_NAME].",
    "dev:5959": "[Custom Diffusion|MODEL][CITE] introduces the [fine-tuning|STAGE] of only the key and value components of the cross-attention layer, enabling multi-subject image generation.",
    "dev:7596": "The quantitative results in Table 2 show that our method is second only to [Zip-NeRF|MODEL], and we outperform other methods with real-time rendering capability ( [3DGS|MODEL] and its variants).",
    "dev:7914": "First, we test the capabilities for non-linear trajectory estimation on the real-world dataset [EVIMO2|DATASET] [CITE], with additional results on the synthetic [MultiFlow|DATASET] dataset [CITE], which we use for [pre-training|STAGE] (4.1).",
    "dev:9652": "Other competitors are [trained|STAGE] using their own settings.",
    "dev:9728": "Its key component is the [GLIP|MODEL] [finetuning|STAGE] process, which introduces a small number of learnable parameters to the frozen [GLIP|MODEL] model and [trains|STAGE] them using few-shot synthetic images and texts employed in the 3D segmentation pipeline.",
    "dev:9818": "A typical approach for adapting a [pretrained|STAGE] model to a new task would be [finetuning|STAGE] the model using an objective function tailored to that new task.",
    "dev:9846": "The [PartNet-Mobility|DATASET] [CITE] dataset includes 45 object categories.",
    "dev:11681": "We present [LayoutDETR|MODEL] for customizable layout design.",
    "dev:12669": "Meanwhile, [nuScenes|DATASET] [CITE] has 1000 driving scenes; 850 are for training and validation, with the remaining 150 for testing. 16 classes are used for LiDAR semantic segmentation, following the amalgamation of akin classes and the removal of rare ones.",
    "dev:13739": "Ablation experiments are conducted on the [Spring|DATASET] [CITE] dataset based on [SEA-RAFT(S)|MODEL].",
    "dev:13922": "Table 6 presents the [fine-tuning|STAGE] [accuracy|METRIC] on [ImageNet-1k|DATASET] with different [image resolutions|HPARAM_NAME] ([224 × 224|HPARAM_VALUE] or [384 × 384|HPARAM_VALUE]), compared with representative conventional approaches.",
    "dev:13976": "Furthermore, [FSVGP|MODEL] can reduce real dataset issues such as copyright, personal information, and social bias.",
    "dev:14140": "Therefore, we follow [CITE] to adopt [F1 score|METRIC] (primary), [recall|METRIC] and [precision|METRIC] as our evaluation metrics.",
    "dev:14347": "Comparisons In our evaluation, we benchmark our method against other methods focused on shape representation through basic geometric primitives, such as [VP|MODEL][CITE]with 32 cuboids (increased compare to their original paper), [CVXNet|MODEL] [CITE] with 64 convexes (same as their paper), and [BSPNet|MODEL] [CITE] with 64 convexes (same as their paper).",
    "dev:15087": "To address these constraints, the concept of open-domain [instruction tuning|STAGE] [CITE] is conceived.",
    "dev:16563": "The first single-modality 3D gait recognition framework is [trained|STAGE] on [SUSTech1K|DATASET] using point clouds.",
    "dev:16937": "[Transformer|MODEL] [CITE] has not only achieved remarkable success in Natural Language Processing (NLP) but has also shown strong performance in computer vision, including classification [CITE], detection [CITE], and segmentation [CITE].",
    "dev:17087": "To exemplify the capability of our method in localizing a large number of keypoints, we uniformly adopt [COCO-Wholebody|DATASET] as our dataset and employ group-based and global perceived pruning by default for ablation experiments.",
    "dev:17256": "If it exceeds 10%, the entire network undergoes [fine-tuning|STAGE]. 3. Model evaluation on the target domains.",
    "dev:17260": "[DisMAE|MODEL] consistently and significantly outperforms all baseline models in terms of both average and [overall accuracy|METRIC].",
    "dev:19567": "[Dolphins|MODEL] is able to understand different ODDs such as weather conditions (as depicted in Figures 7 and 8), and illumination (as shown in Figures 5 and 10); Traffic conditions.",
    "dev:19878": "To save [GPT-4|MODEL] resources, we mainly compare vision modules on a 10% mini-set comprising 18 routes from 9 regions.",
    "dev:20740": "Prior reward [fine-tuning|STAGE] methods for diffusion models mainly fall under three categories: reward-based loss reweighting [CITE], dataset augmentation [CITE], and backpropagation through the reward model [CITE].",
    "dev:21421": "[WS3D|MODEL] [CITE] utilizes center clicks to annotate the coarse location of the objects in BEV for producing the initial cylindrical object proposals, followed by the refinement process at the [second stage|STAGE] with few accurate 3D labels.",
    "dev:21620": "While the proposed [Octopus|MODEL] model also formulates plans and code, its distinguishing feature is the seamless integration of visual input in program and code generation.",
    "dev:21735": "[Octopus|MODEL] Demonstrates Superior Task Generalization.Table 3 underscores [Octopus|MODEL]'s strong performance, evidencing its consistent edge over standalone language models in task completion.",
    "dev:23551": "Specifically, flow matching involves [training|STAGE] a neural network εθ to predict the velocity v of the noisy input zt with the straight-line trajectory.",
    "dev:23588": "We use the renderings provided by [G-Objaverse|DATASET] [CITE] and choose a high-quality subset with around 176K 3D instances, where each consists of 40 random views.",
    "dev:23601": "Both the autoencoding model and the diffusion model are [trained|STAGE] for [800K|HPARAM_VALUE] [iterations|HPARAM_NAME], which take around 7 days with 8 A100 GPUs in total.",
    "dev:25479": "Fig. 2 illustrates the primary workflow of our proposed [PEMP|MODEL], which comprises three learning processes: Visual prompt learning, Textual prompt learning, and Two-level prompt alignment via contrastive learning.",
    "dev:26308": "Many works [CITE] have tried to optimize [NeRF|MODEL] from noisy pose or without pose.",
    "dev:27194": "To realize fast [inference|STAGE], the sampling strategy in [MaskGIT|MODEL] was adopted to predict [VQGAN|MODEL] codes simultaneously.",
    "dev:27213": "Though such knowledge could be introduced by extra pose condition as indicated in [HumanSD|MODEL] [CITE], [Pose-ControlNet|MODEL] [CITE], [T2I-Adapter|MODEL] [CITE], these models are hard to use because of the requirement of providing extra input.",
    "dev:28109": "[EfficientViT|MODEL] [CITE] and [MobileViTv2|MODEL] [CITE] introduce self-attention approximations for linear complexity with minor accuracy impacts.",
    "val:404": "For reference views, we sample [Nr|HPARAM_NAME]=[4|HPARAM_VALUE] views from the dataset images randomly.",
    "val:922": "Both terms, p(zt) and p(y | zt, zi), are reflected in our framework as two separate [training stages|STAGE] (see Figure 2).",
    "val:1234": "To validate the performance and generalizability of our method for sparse view reconstruction, we employed a series of datasets with distinct characteristics, including [Hypersim|DATASET] [CITE], a synthetic indoor dataset (from which we avoided scenes already used in [training|STAGE] the deceptive diffusion model), [ScanNet|DATASET] [CITE], a real-world indoor dataset, [LLFF|DATASET] [CITE], a real-world facing-forward dataset, and [Mip-NeRF 360|DATASET] [CITE], a real-world 360-degree outdoor dataset.",
    "val:2531": "On the other hand, Recent [NeRFusion|MODEL] [CITE] and [Block-NeRF|MODEL] [CITE] handle large-scale scenes by incrementally reconstructing a global scene representation by fusing local voxel representations.",
    "val:2609": "The previous NIRs conducted experiments on different types of scenes, thus we consider the following datasets to cover: a) Object-scale scenes, i.e.. [360Capture|DATASET] [CITE]; b) Large-scale synthetic scenes, i.e..",
    "val:3672": "[ALBEF|MODEL] [CITE] further proposes to leverage a momentum distillation mechanism that alleviates the weak correlation between noisy image text pairs to improve multimodal semantic learning.",
}

if __name__ == "__main__":
    out, used = [], set()
    for line in open(HERE / f"{RUN}.txt", encoding="utf-8"):
        if line.startswith("#"):
            out.append(line)
            continue
        key, title, body = line.rstrip("\n").split("\t", 2)
        if key in LAB:
            used.add(key)
        out.append(f"{key}\t{title}\t{LAB.get(key, body)}\n")
    assert used == set(LAB), set(LAB) - used
    (HERE / f"{RUN}_done.txt").write_text("".join(out), encoding="utf-8")
    print(RUN, "labelled", len(LAB), "of", sum(1 for l in out if not l.startswith("#")), "sentences with spans")
