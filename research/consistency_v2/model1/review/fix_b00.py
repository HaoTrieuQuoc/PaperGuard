"""Hand corrections (Claude) for dev_b00: id -> corrected line. Writes dev_b00_done.txt."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIX = {
    13948: "These results suggest that [FSVGP|MODEL] is even more effective for recognizing more detailed 3D object structures.",
    24144: "As can be seen in the second line of Table 2, the transition from [Swin|MODEL]'s patch-merging layers to ViLMA layers add +[0.4|VALUE] and +[2.2|VALUE] points on [DocVQA|DATASET] and [ChartQA|DATASET] respectively.",
    5437: "Compared to the SOTA mmWave HPE method, our method [mmDiff|MODEL](G,L,T,S) outperforms the [P4Transformer|MODEL] [CITE] by [12.8%|VALUE] ([MPJPE|METRIC]) and [11.3%|VALUE] ([PA-MPJPE|METRIC]).",
    13929: "Furthermore, [FSVGP|MODEL] ([VG-FractalDB-1k|DATASET]) improves the [average accuracy|METRIC] in [fine-tuning|STAGE] performance by +[0.4%|VALUE] compared to the latest FDSL method ([PC-FractalDB|DATASET]).",
    25477: "where, y represents the ground truth class, U is the total number of classes, sim(·) denotes cosine similarity, and τ is a learnable temperature parameter.",
    25369: "We show a significant improvement in quality in the [SI-HDR|DATASET] Benchmark [CITE] while achieving state-of-the-art performance on 3 of the other 4 datasets.",
    20039: "For instance, we obtain [16.9%|VALUE] [average robust accuracy|METRIC] gain at =0.5 compared to Mao et al. [CITE] and this discrepancy becomes more larger ([16.9%|VALUE]→[28.9%|VALUE]) as is larger (0.5→1.0).",
    25703: "where the [temperature|HPARAM_NAME] coefficient τ default set to [0.2|HPARAM_VALUE] [CITE], and we assume O and Z are one-to-one matched according to the index.",
    1839: "While comparing to the [CLIP|MODEL] baseline, using the default template, on some datasets like [EuroSAT|DATASET], the improvement is up to [19.8%|VALUE] and [18.2%|VALUE], and on average our [MPVR|MODEL] improves upon [CLIP|MODEL] by [5.0%|VALUE] and [4.5%|VALUE] while averaging the results on 20 datasets, with [GPT|MODEL] and [Mixtral|MODEL] LLMs respectively.",
    13496: "We also compare with the [Custom Diffusion|MODEL] baseline, which optimizes the c*i and s*i for color and shape, along with key and value projection matrices in the diffusion models.",
    6231: "We implement our model using PyTorch [CITE] with [training|STAGE] on an NVIDIA RTX 4090 GPU and [testing|STAGE] on a Tesla V100 GPU.",
    6240: "Furthermore, despite employing only one-step [inference|STAGE], our [MotionLCM|MODEL] can approximate or even surpass the performance of [MLD|MODEL] [CITE] ([DDIM|MODEL] [CITE] [50|HPARAM_VALUE] [steps|HPARAM_NAME]).",
    16569: "In detail, the [HITSZ-VCM|DATASET] dataset [CITE] contains 927 valid identities with image sequences.",
    5525: "In contrast, our approach introduces a \"view dropout\" technique, which randomly samples a limited number of views for [training|STAGE] in each iteration.",
    14546: "Novel view synthesis quality is measured via [PSNR|METRIC], [SSIM|METRIC] [CITE], and [LPIPS|METRIC] (×100) [CITE].",
    12701: "Our AE demonstrated a [0.24|VALUE] [mIoU|METRIC] improvement over the FNN.",
    18952: "Tab. tab:NAScomparisonalphas compares [SuperFedNAS|MODEL] with the baselines on different degrees of non-iidness (0.1, 1, 100).",
    3798: "With our loss formulation, the advantage of Rj,ID1,ID2(t) in Eq. (5) is also evident when compared against a model trained without this term ([AUC|METRIC] [0.850|VALUE]).",
    23652: "As shown in Figure 2(b), our proposed method achieves significant superiority over existing camera-based methods in terms of geometry ([IoU|METRIC]) and semantics ([mIoU|METRIC]).",
    25782: "As shown in Table 4, whether in [1×|HPARAM_VALUE] or [3×|HPARAM_VALUE] [schedules|HPARAM_NAME], the improvement brought by detection [pre-training|STAGE] on [AP75|METRIC] is more pronounced than one on [AP50|METRIC]. Under the [1×|HPARAM_VALUE] [schedule|HPARAM_NAME] on [OHD-SJTU-S|DATASET], compared to [DetReg|MODEL], [MutDet|MODEL] improves by [0.11%|VALUE], [4.86%|VALUE], and [2.16%|VALUE] in [AP50|METRIC], [AP75|METRIC], and [AP50:95|METRIC], respectively.",
    10219: "Finally, compared to the state-of-the-art supervised model [LFP|MODEL], our few-shot (10 examples) [VidAssist|MODEL] achieves comparable performances, even outperforming in several cases (e.g., +[4.81%|VALUE] boost in T=4 steps for the [COIN|DATASET] dataset).",
    10036: "Both [SAGS|MODEL] and [SAGS-Lite|MODEL] models achieve a real-time rendering speed, with over [100|VALUE] [FPS|METRIC] under all scenes, on par with the [Scaffold-GS|MODEL] and [3D-GS|MODEL] methods.",
    26798: "With respect to [VisualGenome|DATASET], we meticulously replicate [OWL-ViT|MODEL]'s preprocessing steps by eliminating all detection annotations that correspond to the names of [LVIS|DATASET]'s rare categories.",
    20057: "Here, we notice that our proposed self-adaptation schemes (3.2) play a crucial role for the gains: , it contributes to a [4.6%|VALUE] gain in [certified accuracy|METRIC] ([29.6%|VALUE]→[34.2%|VALUE]) at =0.5. Regarding the clean [accuracy|METRIC], our framework notably shows only a [0.6%|VALUE] gap =0.5 compared to [CLIP|MODEL].",
    20186: "During [training|STAGE], we use the [Adam|OPTIMIZER] optimizer [CITE] with parameters [β1|HPARAM_NAME]=[0.9|HPARAM_VALUE] and [β2|HPARAM_NAME]=[0.999|HPARAM_VALUE]. The [learning rate|HPARAM_NAME] was set to [10-5|HPARAM_VALUE] to initialize the training for [100|HPARAM_VALUE] [epochs|HPARAM_NAME].",
    24323: "For instance, the inclusion of fixation-based explanations elevates the [SM score|METRIC] from [0.356|VALUE] to [0.378|VALUE], which emphasizes the role of semantic comprehension in fostering precise and interpretable scanpath predictions.",
    15575: "For evaluation metrics, we use [position accuracy|METRIC] (<δxavg), [occlusion accuracy|METRIC] ([OA|METRIC]), and [average Jaccard|METRIC] ([AJ|METRIC]). <δxavg calculates [position accuracy|METRIC] for the points visible in ground-truth.",
    15726: "For example, if the first tool in a tool sequence is image classification, we randomly sample an image (e.g. \"16611.jpg\") from [ImageNet|DATASET] as the input.",
    13673: "To explicitly enforce this, we fix [β1|HPARAM_NAME]=[0|HPARAM_VALUE], such that the network is encouraged to optimize for the L1 loss when possible.",
    11008: "Comparisons on [Gait3D|DATASET] and [GREW|DATASET].",
    16598: "Asymmetric FC Layer Structure is used in multi-domain tasks, for example, [IDR|MODEL] [CITE] for VIS-NIR face recognition.",
    2723: "We compare our method with the [SFA|MODEL], with both methods [trained|STAGE] on the long-tailed version of [CIFAR-10|DATASET], incorporating symmetric label noise of 0.6 and asymmetric label noise of 0.4. Additionally, we present the [AUC|METRIC] results for both methods specifically for the `Few' class set.",
    23799: "Furthermore, dynamic refinement with the deformable convolutions offers efficient and flexible contextual modeling, improving [IoU|METRIC] and [mIoU|METRIC] by [2.55|VALUE] and [1.99|VALUE], respectively.",
    16789: "Region-based models, following [Mask R-CNN|MODEL] [CITE].",
    8198: "On the most challenging [VOID150|DATASET] [CITE] benchmark (about 0.05% depth coverage), [OGNI-DC|MODEL] improves [MAE|METRIC] by [34.2%|VALUE] (from [0.397|VALUE] to [0.261|VALUE]) compared to the best-performing prior work [VPP4DC|MODEL] [CITE].",
}

src = HERE / "dev_b00.txt"
out = []
for line in open(src, encoding="utf-8"):
    if line.startswith("#"):
        out.append(line)
        continue
    i, _, body = line.rstrip("\n").partition("\t")
    out.append(f"{i}\t{FIX.get(int(i), body)}\n")
(HERE / "dev_b00_done.txt").write_text("".join(out), encoding="utf-8")
print("corrected", len(FIX), "of", sum(1 for l in out if not l.startswith("#")))
