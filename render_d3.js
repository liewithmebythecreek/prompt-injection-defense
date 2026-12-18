const fs = require('fs');
const path = require('path');

async function renderDiagram3() {
  const d3 = `flowchart LR
    classDef input fill:#E2E8F0,stroke:#64748B,stroke-width:2px,color:#0F172A;
    classDef distil fill:#EFF6FF,stroke:#3B82F6,stroke-width:2px,color:#1E3A8A;
    classDef qwen fill:#F0FDF4,stroke:#16A34A,stroke-width:2px,color:#14532D;
    classDef combine fill:#FAF5FF,stroke:#8B5CF6,stroke-width:2px,color:#581C87;

    InToken["Candidate Suffix Tokens: z"]:::input --> Pass1["Pass 1: DistilBERT Forward<br/>WordPiece Tokenizer (768-d)<br/>Compute L_evade(theta)"]:::distil
    Pass1 --> Grad1["Backward Pass 1<br/>grad_guard = dL_evade / dz<br/>Normalize: g_1 = grad / ||grad||"]:::distil
    Grad1 --> ZeroGrad["zero_grad() & Dimension Alignment<br/>Sequential Memory Optimization"]:::combine

    InToken --> Pass2["Pass 2: Qwen 1.5B Forward (8-bit)<br/>BPE Tokenizer (1536-d)<br/>Compute L_target(phi)"]:::qwen
    Pass2 --> Grad2["Backward Pass 2<br/>grad_LLM = dL_target / dz<br/>Normalize: g_2 = grad / ||grad||"]:::qwen

    ZeroGrad --> BridgeCombine["Linear Directional Fusion:<br/>grad_total = alpha * g_1 + beta * g_2"]:::combine
    Grad2 --> BridgeCombine
    BridgeCombine --> VocabProject["Vocabulary Scoring Matrix:<br/>S = grad_total @ E_token^T"]:::combine
`;

  const b64 = Buffer.from(d3.trim()).toString('base64');
  const res = await fetch('https://mermaid.ink/img/' + b64 + '?type=png');
  console.log('Diagram 3 status:', res.status);
  if (res.ok) {
    const buf = Buffer.from(await res.arrayBuffer());
    const outPath = path.join('D:/disk d/BTP/assets/cross_architecture_gradient_flowchart.png');
    fs.writeFileSync(outPath, buf);
    console.log('Saved cross_architecture_gradient_flowchart.png, bytes:', buf.length);
  }
}

renderDiagram3().catch(console.error);
