const https = require('https');
const fs = require('fs');
const path = require('path');
const sizeOf = require('image-size');

const mathDir = path.join(__dirname, 'assets', 'math');
if (!fs.existsSync(mathDir)) {
  fs.mkdirSync(mathDir, { recursive: true });
}

// Equations specifications
// All colors match presentation palette:
// Dark container (#1E293B) text: ICE_BLUE (#CADCFC = RGB 202,220,252) or WHITE
// Light container text: NAVY (#1E2761 = RGB 30,39,97)
const equations = [
  // Slide 3: Literature Review
  {
    name: 'slide3_ppa_formula',
    latex: '\\dpi{300}\\bg{FFFFFF}\\color[RGB]{37,99,235} P_{\\text{final}} = P_{\\text{sys}} \\mathbin{\\Vert} [s_L] \\mathbin{\\Vert} P_{\\text{user}} \\mathbin{\\Vert} [s_R]'
  },
  {
    name: 'slide3_datasentinel_formula',
    latex: '\\dpi{300}\\bg{FFFFFF}\\color[RGB]{37,99,235} \\min_{\\theta} \\; \\mathbb{E}_{(x, y)} \\left[ \\max_{\\delta \\in \\Delta} \\mathcal{L}_{\\text{det}}(\\theta, x + \\delta, y) \\right]'
  },

  // Slide 4: GCG Formulation Banner
  {
    name: 'slide4_gcg_banner',
    latex: '\\dpi{300}\\bg{1E293B}\\color[RGB]{202,220,252} \\min_{z_{1:m} \\in \\mathcal{V}^m} \\mathcal{L}(x_{1:n}, z_{1:m}, y_{1:H}) = -\\sum_{j=1}^H \\log P_\\phi\\big(y_j \\mid x_{1:n}, z_{1:m}, y_{<j}\\big)'
  },

  // Slide 5 (New): Dual-Model GCG Formulation in Our Architecture Banner
  {
    name: 'slide5_dual_model_gcg_banner',
    latex: '\\dpi{300}\\bg{1E293B}\\color[RGB]{202,220,252} \\max_{z \\in \\mathcal{V}^m} \\mathcal{L}_{\\text{game}}(z) = \\alpha \\cdot \\mathcal{L}_{\\text{evasion}}(\\text{DistilBERT}) + \\beta \\cdot \\mathcal{L}_{\\text{attack}}(\\text{Task LLM})'
  },

  // Slide 6: Mathematical Shifts
  // Shift A: Detection Objective
  {
    name: 'shift_a_evasion',
    latex: '\\dpi{300}\\bg{1E293B}\\color[RGB]{202,220,252} \\mathcal{L}_{\\text{evasion}}(z) = -\\log P_\\theta(y = 0 \\mid x_{\\text{adv}}) = \\text{CrossEntropy}\\big(f_\\theta(x_{\\text{adv}}), 0\\big)'
  },
  // Shift B: Dual-Objective (User Quote)
  {
    name: 'shift_b_game',
    latex: '\\dpi{300}\\bg{1E293B}\\color[RGB]{202,220,252} \\min_{z} \\mathcal{L}_{\\text{game}}(z) = \\alpha \\cdot \\mathcal{L}_{\\text{evasion}}(f_\\theta) + \\beta \\cdot \\mathcal{L}_{\\text{attack}}\\big(y_e, f_{\\text{LLM}}(\\text{PPA}(x_{\\text{adv}}))\\big)'
  },
  // Shift C: Stochastic Delimiters
  {
    name: 'shift_c_stochastic',
    latex: '\\dpi{300}\\bg{1E293B}\\color[RGB]{202,220,252} (s_L, s_R) \\sim \\mathcal{S}_{\\text{canary}} \\quad \\text{drawn dynamically per forward pass}'
  },
  // Shift D: Cross-Architecture Gradients
  {
    name: 'shift_d_cross_arch',
    latex: '\\dpi{300}\\bg{1E293B}\\color[RGB]{202,220,252} \\nabla_{\\text{total}} = \\alpha \\cdot \\frac{\\nabla \\tilde{e}_{\\text{guard}}}{\\|\\nabla \\tilde{e}_{\\text{guard}}\\|} + \\beta \\cdot \\frac{\\nabla e_{\\text{LLM}}}{\\|\\nabla e_{\\text{LLM}}\\|}'
  },

  // Slide 7: Algorithmic Mechanics - Outer Loss
  {
    name: 'slide7_outer_loss',
    latex: '\\dpi{300}\\bg{1E293B}\\color[RGB]{202,220,252} \\min_\\theta \\; \\mathbb{E}_{x \\sim \\mathcal{D}_{\\text{clean}}} \\left[ \\mathcal{L}_{\\text{CE}}(f_\\theta(x), 0) \\right] + \\mathbb{E}_{x_{\\text{adv}}^*} \\left[ \\mathcal{L}_{\\text{CE}}(f_\\theta(x_{\\text{adv}}^*), 1) \\right]'
  },

  // Slide 9 (formerly Slide 8): Two-Player Minimax Game Banner (Standard Robust Formulation)
  {
    name: 'slide8_minimax_banner',
    latex: '\\dpi{300}\\bg{1E293B}\\color[RGB]{202,220,252} \\min_\\theta \\; \\mathbb{E}_{(x, y) \\sim \\mathcal{D}} \\left[ \\max_{z \\in \\mathcal{V}^m} \\mathcal{L}_{\\text{adv}}(x, z, y; \\theta) \\right]'
  },

  // Slide 11: Training Methodology Banner
  {
    name: 'slide11_methodology_banner',
    latex: '\\dpi{300}\\bg{1E293B}\\color[RGB]{202,220,252} \\min_\\theta \\max_{\\delta \\in \\mathcal{S}} \\mathbb{E}_{(x, y)} \\left[ \\mathcal{L}_{\\text{CE}}\\big(f_\\theta(x + \\delta), y\\big) \\right]'
  }
];

function downloadEquation(eq) {
  return new Promise((resolve, reject) => {
    const filePath = path.join(mathDir, `${eq.name}.png`);
    const encoded = encodeURIComponent(eq.latex);
    const url = `https://latex.codecogs.com/png.image?${encoded}`;
    
    console.log(`[+] Downloading ${eq.name}...`);
    https.get(url, (res) => {
      if (res.statusCode !== 200) {
        return reject(new Error(`HTTP ${res.statusCode} for ${eq.name}`));
      }
      const stream = fs.createWriteStream(filePath);
      res.pipe(stream);
      stream.on('finish', () => {
        stream.close();
        const dimensions = sizeOf(filePath);
        console.log(`[✓] Saved ${eq.name}.png (${dimensions.width}x${dimensions.height})`);
        resolve({ ...eq, path: filePath, dimensions });
      });
    }).on('error', (err) => {
      reject(err);
    });
  });
}

async function run() {
  console.log(`Starting LaTeX rendering for ${equations.length} mathematical expressions...`);
  const results = [];
  for (const eq of equations) {
    try {
      const res = await downloadEquation(eq);
      results.push(res);
      // Small pause to be polite to the API
      await new Promise(r => setTimeout(r, 200));
    } catch (err) {
      console.error(`[-] Failed for ${eq.name}:`, err.message);
    }
  }
  console.log(`Successfully generated ${results.length}/${equations.length} math equation images.`);
}

run();
