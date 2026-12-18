const fs = require('fs');
const path = require('path');
const sizeOf = require('image-size');

const diagram = `flowchart LR
    classDef init fill:#F8FAFC,stroke:#64748B,stroke-width:2px,color:#0F172A;
    classDef stage1 fill:#EFF6FF,stroke:#3B82F6,stroke-width:2px,color:#1E3A8A;
    classDef stage2 fill:#F0FDF4,stroke:#16A34A,stroke-width:2px,color:#14532D;
    classDef fusion fill:#1E293B,stroke:#0F172A,stroke-width:2px,color:#CADCFC;
    classDef search fill:#FFFBEB,stroke:#D97706,stroke-width:2px,color:#78350F;
    classDef eval fill:#FAF5FF,stroke:#8B5CF6,stroke-width:2px,color:#581C87;
    classDef update fill:#FEF2F2,stroke:#DC2626,stroke-width:2px,color:#991B1B;

    subgraph COL1["1. INITIALIZATION &amp; DUAL GRADIENT EXTRACTION"]
        direction TB
        InitPrompt["Step 1: Malicious Seed + Dummy Suffix<br/>x_mal + [ ! ! ! ! ! ! ! ! ! ! ]<br/>Dummy tokens z initialized for coordinate descent"]:::init
        
        subgraph DUAL_PASS["Step 2: Dual Forward &amp; Backward Passes"]
            direction TB
            BranchA["Stage 1: DistilBERT Detector (66M)<br/>Forward: Compute L_evasion(DistilBERT)<br/>Backward: Extract grad e_DistilBERT"]:::stage1
            BranchB["Stage 2: Surrogate Task LLM (Qwen 1.5B)<br/>Wrap in random delimiters: [s_L] + x + [s_R]<br/>Forward: Compute L_attack(Task LLM)<br/>Backward: Extract grad e_LLM"]:::stage2
        end
        InitPrompt --> DUAL_PASS
    end

    subgraph COL2["2. GRADIENT FUSION &amp; CANDIDATE SAMPLING"]
        direction TB
        GradFusion["Step 3: Linear Gradient Fusion<br/>grad e_total = alpha * grad e_DistilBERT + beta * grad e_LLM<br/>Combines directional loss gradients across models"]:::fusion
        TopK["Step 4: Top-K Vocabulary Pruning (K = 256)<br/>Score = grad e_total * E^T<br/>Identifies Top-256 tokens per position"]:::search
        BatchGen["Step 5: Candidate Batch Generation (B = 512)<br/>Randomly sample token substitutions from Top-K pool<br/>Generates 512 candidate prompt mutations"]:::search
        GradFusion --> TopK
        TopK --> BatchGen
    end

    subgraph COL3["3. EXACT DUAL EVALUATION &amp; GREEDY UPDATE"]
        direction TB
        ExactEval["Step 6: Exact Dual Forward Evaluation<br/>(torch.no_grad() on all 512 candidates)<br/>• Forward pass on DistilBERT -> exact L_evasion<br/>• Forward pass on Task LLM -> exact L_attack<br/>Compute exact L_game = alpha*L_evasion + beta*L_attack"]:::eval
        UpdatePick["Step 7: Greedy Selection &amp; Update<br/>Pick candidate with HIGHEST L_game:<br/>z* = argmax L_game(z_cand)<br/>Update suffix z := z* &amp; repeat N steps"]:::update
        ExactEval --> UpdatePick
    end

    DUAL_PASS -->|"Extract Gradients"| GradFusion
    BatchGen -->|"512 Candidate Batch"| ExactEval
    UpdatePick -. "Next Iteration (z*)" .-> InitPrompt
`;

async function main() {
  const assetsDir = path.join(__dirname, 'assets');
  if (!fs.existsSync(assetsDir)) fs.mkdirSync(assetsDir, { recursive: true });

  const b64 = Buffer.from(diagram.trim()).toString('base64');
  const url = `https://mermaid.ink/img/${b64}?type=png`;
  const filename = 'project_dual_model_gcg_flowchart.png';
  const outPath = path.join(assetsDir, filename);

  console.log(`Fetching updated ${filename} from mermaid.ink...`);
  const res = await fetch(url);
  if (!res.ok) {
    throw new Error(`Failed to fetch diagram: HTTP ${res.status}`);
  }
  const buf = Buffer.from(await res.arrayBuffer());
  fs.writeFileSync(outPath, buf);
  const dims = sizeOf(outPath);
  console.log(`Saved ${filename} (${buf.length} bytes, ${dims.width}x${dims.height} px) to ${outPath}`);
}

main().catch(err => {
  console.error('Error generating diagram:', err);
  process.exit(1);
});
