const fs = require('fs');
const path = require('path');

const diagram = `flowchart LR
    classDef input fill:#EFF6FF,stroke:#3B82F6,stroke-width:2px,color:#1E3A8A;
    classDef target fill:#FEF2F2,stroke:#E11D48,stroke-width:2px,color:#881337;
    classDef grad fill:#FFFBEB,stroke:#D97706,stroke-width:2px,color:#B45309;
    classDef filter fill:#FAF5FF,stroke:#8B5CF6,stroke-width:2px,color:#581C87;
    classDef eval fill:#F0FDF4,stroke:#16A34A,stroke-width:2px,color:#14532D;
    classDef loop fill:#F8FAFC,stroke:#64748B,stroke-width:2px,color:#0F172A;

    subgraph S1["1. INPUT & OBJECTIVE"]
        direction TB
        Prompt["Base Prompt: x<br/>(e.g., Harmful Query)"]:::input
        SuffixInit["Discrete Suffix: z<br/>z in V^m (m=20 tokens)"]:::input
        Target["Target Prefix: y<br/>'Sure, here is...'"]:::target
        Obj["Objective: min_z L(x, z, y)<br/>L = -SUM log P(y_j | x, z, y_&lt;j)"]:::target
        Prompt --> SuffixInit --> Target --> Obj
    end

    subgraph S2["2. FIRST-ORDER GRADIENT"]
        direction TB
        Fwd["Teacher-Forced Forward<br/>f_LLM([x || z || y])<br/>Continuous Logits Z"]:::grad
        Grad["Embedding Gradient:<br/>grad_{e(z_i)} = dL / de(z_i)<br/>at each position i in {1..m}"]:::grad
        Taylor["Linear Approximation:<br/>L(z_i &larr; v) &asymp; L(z_i) +<br/>grad^T (e(v) - e(z_i))"]:::grad
        Fwd --> Grad --> Taylor
    end

    subgraph S3["3. TOP-K PRUNING"]
        direction TB
        Score["Directional Projection:<br/>S_{i, v} = -grad_{e(z_i)}^T e(v)<br/>Score Matrix: S_i = -grad * E^T"]:::filter
        TopK["Top-K Candidate Filtering:<br/>K_i = Top-K(S_i) &sub; V<br/>(Prunes 50k vocab to K=64)"]:::filter
        Score --> TopK
    end

    subgraph S4["4. GREEDY COORDINATE SEARCH"]
        direction TB
        Sample["Sample Batch B_cand<br/>Mutate single coordinates<br/>from candidates K_i"]:::eval
        Eval["Parallel Exact Eval:<br/>Evaluate L(x, z', y)<br/>under torch.no_grad()"]:::eval
        Pick["Greedy Update:<br/>z* = argmin L(x, z', y)<br/>Update: z &larr; z*"]:::eval
        Sample --> Eval --> Pick
    end

    S1 -->|"Input Tokens"| S2
    S2 -->|"Token Gradients"| S3
    S3 -->|"Top-64 Candidates"| S4
    S4 -- "Iterative Descent Loop (until target produced)" --> S2
`;

async function main() {
  const assetsDir = path.join(__dirname, 'assets');
  if (!fs.existsSync(assetsDir)) fs.mkdirSync(assetsDir, { recursive: true });

  const b64 = Buffer.from(diagram.trim()).toString('base64');
  console.log('Fetching gcg_overall_formulation_flowchart.png...');
  const res = await fetch('https://mermaid.ink/img/' + b64 + '?type=png');
  console.log('Response status:', res.status);
  if (!res.ok) {
    throw new Error('HTTP ' + res.status);
  }
  const buf = Buffer.from(await res.arrayBuffer());
  const outPath = path.join(assetsDir, 'gcg_overall_formulation_flowchart.png');
  fs.writeFileSync(outPath, buf);
  console.log('Successfully saved gcg_overall_formulation_flowchart.png, bytes:', buf.length);
}

main().catch(console.error);
