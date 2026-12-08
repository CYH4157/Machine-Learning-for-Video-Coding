"""Encoder-side patch for DCVC-FM (microsoft/DCVC @cbdae87, DCVC-family/DCVC-FM).

    python patch_dcvc_fm.py <path to DCVC-FM folder>

Idempotent. Changes (decoder and model weights untouched; every P frame's q index is already
signalled in its SPS, so the stock decoder decodes the result - test_helper's decode pass
asserts the decoded PSNR equals the encoder's):

1. Bitstream file name includes the P-frame q index (q_i alone collides when several rate
   points share q_i, e.g. clamped at 63).
2. Periodic quality refresh: --refresh_period K --refresh_dq D codes every K-th P frame
   with q_index_p + D (clamped to 63). On near-static content (TestSeq1 / Mobcal) DCVC-FM
   spends ~0.001 bpp per P frame and Y-PSNR drifts down ~1.5 dB over 120 frames; a periodic
   higher-quality P frame restores the reference quality, similar to HM's hierarchical
   QP offsets in LDB.
3. --q_offsets_p "o1,o2,...": optional per-position q offsets inside the rate GOP (default off).
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
th = root / "src/utils/test_helper.py"
tv = root / "test_video.py"
s = th.read_text()

# 1. file name
s = s.replace("f\"{args['seq']}_q{args['q_index_i']}.bin\")",
              "f\"{args['seq']}_qi{args['q_index_i']}_qp{args['q_index_p']}.bin\")")

# 2/3. arguments
if "--refresh_period" not in s:
    s = s.replace(
        "    parser.add_argument('--reset_interval', type=int, default=32, required=False)\n",
        "    parser.add_argument('--reset_interval', type=int, default=32, required=False)\n"
        "    parser.add_argument('--refresh_period', type=int, default=0, required=False)\n"
        "    parser.add_argument('--refresh_dq', type=int, default=0, required=False)\n"
        "    parser.add_argument('--q_offsets_p', type=str, default='', required=False)\n")

HELPER = '''

def get_p_q(args, frame_idx):
    """q index for a P frame (encoder-side refresh / GOP offsets; signalled in the SPS)."""
    q = args['q_index_p']
    offs = args.get('q_offsets_p', '')
    if offs:
        o = [int(t) for t in offs.split(',')]
        q += o[frame_idx % len(o)]
    k = args.get('refresh_period', 0)
    if k > 0 and frame_idx % k == 0:
        q += args.get('refresh_dq', 0)
    return max(0, min(63, q))
'''
if "def get_p_q(" not in s:
    s = s.replace("\n\ndef run_one_point_fast(", HELPER + "\n\ndef run_one_point_fast(", 1)

# use it in both encode loops
s = s.replace("result = p_frame_net.encode(x_padded, dpb, args['q_index_p'], fa_idx)",
              "result = p_frame_net.encode(x_padded, dpb, get_p_q(args, frame_idx), fa_idx)")
s = s.replace("                    'qp': args['q_index_p'],\n",
              "                    'qp': get_p_q(args, frame_idx),\n")
s = s.replace("result = p_frame_net.encode(x_padded, dpb, args['q_index_p'], fa_idx, sps_id,",
              "result = p_frame_net.encode(x_padded, dpb, get_p_q(args, frame_idx), fa_idx, sps_id,")
n_use = s.count("get_p_q(args, frame_idx)") - s.count("def get_p_q(args, frame_idx)")
assert n_use == 3, n_use
th.write_text(s)

t = tv.read_text()
if "cur_args['refresh_period']" not in t:
    t = t.replace("                cur_args['reset_interval'] = args.reset_interval\n",
                  "                cur_args['reset_interval'] = args.reset_interval\n"
                  "                cur_args['refresh_period'] = args.refresh_period\n"
                  "                cur_args['refresh_dq'] = args.refresh_dq\n"
                  "                cur_args['q_offsets_p'] = args.q_offsets_p\n")
    assert "cur_args['refresh_period']" in t
tv.write_text(t)

# 4. encoder-side latent refinement (test-time optimisation of the contextual latent y)
#    --tto_iters N --tto_lr LR --tto_lam_scale S
#    For each P frame, y (from the contextual encoder) is refined by Adam to minimise
#        bits(y_q, z_q) / pixels + lambda(q) * MSE_yuv(6:1:1)
#    with straight-through rounding, using the model's own entropy model and decoder.
#    lambda(q) = S * 1.3 * exp(0.1235 q) is the measured RD slope of DCVC-FM (bpp per unit MSE)
#    on the TA sequences, so the refinement keeps the model's operating point. Motion latent,
#    hyperprior, model weights and decoder are unchanged; the refined y is then quantised and
#    written exactly like the original y.
s = th.read_text()
if "--tto_iters" not in s:
    s = s.replace(
        "    parser.add_argument('--refresh_period', type=int, default=0, required=False)\n",
        "    parser.add_argument('--refresh_period', type=int, default=0, required=False)\n"
        "    parser.add_argument('--tto_iters', type=int, default=0, required=False)\n"
        "    parser.add_argument('--tto_lr', type=float, default=0.02, required=False)\n"
        "    parser.add_argument('--tto_lam_scale', type=float, default=1.0, required=False)\n")
    s = s.replace(
        "        p_frame_net = DMC(ec_thread=args.ec_thread, stream_part=args.stream_part_p, inplace=True)\n",
        "        p_frame_net = DMC(ec_thread=args.ec_thread, stream_part=args.stream_part_p,\n"
        "                          inplace=args.tto_iters <= 0)  # autograd needs non-inplace acts\n")
    s = s.replace(
        "        p_frame_net.eval()\n",
        "        p_frame_net.eval()\n"
        "        if args.tto_iters > 0:\n"
        "            torch.use_deterministic_algorithms(True, warn_only=True)\n"
        "            for prm in p_frame_net.parameters():\n"
        "                prm.requires_grad_(False)\n"
        "            p_frame_net.tto_iters = args.tto_iters\n"
        "            p_frame_net.tto_lr = args.tto_lr\n"
        "            p_frame_net.tto_lam_scale = args.tto_lam_scale\n", 1)
    assert "p_frame_net.tto_iters" in s and "inplace=args.tto_iters" in s
    th.write_text(s)

vm = root / "src/models/video_model.py"
v = vm.read_text()
TTO = '''
    def tto_refine_y(self, y0, x, dpb, context1, context2, context3, y_q_dec, q_index):
        """Encoder-side refinement of the contextual latent (see patch_dcvc_fm.py)."""
        lam = self.tto_lam_scale * 1.3 * math.exp(0.1235 * q_index)
        npix = x.shape[2] * x.shape[3]
        w = torch.tensor([6., 1., 1.], device=x.device, dtype=x.dtype).view(1, 3, 1, 1) / 8
        smin = self.gaussian_encoder.scale_min
        orig_quant = self.quant
        self.quant = lambda t: t + (torch.round(t) - t).detach()
        best_y, best_loss = y0.detach().clone(), None
        y = y0.detach().clone().requires_grad_(True)
        opt = torch.optim.Adam([y], lr=self.tto_lr)
        try:
            with torch.enable_grad():
                for it in range(self.tto_iters + 1):
                    y_pad, ss = self.pad_for_y(y)
                    z = self.contextual_hyper_prior_encoder(y_pad)
                    z_hat = z + (torch.round(z) - z).detach()
                    params = self.contextual_prior_param_decoder(z_hat, dpb, context3, ss)
                    _, y_q, y_hat, s_hat = self.forward_four_part_prior(
                        y, params, self.y_spatial_prior_adaptor_1, self.y_spatial_prior_adaptor_2,
                        self.y_spatial_prior_adaptor_3, self.y_spatial_prior)
                    bits = self.get_y_laplace_bits(y_q, s_hat.clamp(min=smin)).sum() + \\
                        self.get_z_bits(z_hat, self.bit_estimator_z,
                                        self.get_index_tensor(0, x.device)).sum()
                    x_hat, _ = self.get_recon_and_feature(y_hat, context1, context2, context3,
                                                          y_q_dec)
                    mse = (((x_hat.clamp(0, 1) - x) ** 2).mean(dim=(0, 2, 3), keepdim=True)
                           * w).sum()
                    loss = bits / npix + lam * mse
                    lv = loss.item()
                    if best_loss is None or lv < best_loss:
                        best_loss, best_y = lv, y.detach().clone()
                    if it == self.tto_iters:
                        break
                    opt.zero_grad(set_to_none=True)
                    loss.backward()
                    opt.step()
        finally:
            self.quant = orig_quant
        return best_y

    def compress(self, x, dpb, q_index, fa_idx):'''
if "def tto_refine_y(" not in v:
    assert v.count("\n    def compress(self, x, dpb, q_index, fa_idx):") == 1
    v = v.replace("\n    def compress(self, x, dpb, q_index, fa_idx):", TTO, 1)
    hook = "        y = self.contextual_encoder(x, context1, context2, context3, y_q_enc)\n"
    i = v.index("    def compress(self, x, dpb, q_index, fa_idx):")
    j = v.index(hook, i)
    v = v[:j + len(hook)] + (
        "        if getattr(self, 'tto_iters', 0) > 0:\n"
        "            y = self.tto_refine_y(y, x, dpb, context1, context2, context3, y_q_dec, q_index)\n"
    ) + v[j + len(hook):]
    if "\nimport math\n" not in v:
        v = "import math\n" + v
    vm.write_text(v)
print("patched", th, tv, vm)
