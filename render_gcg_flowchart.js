const fs = require('fs');
const path = require('path');

const diagram = `flowchart LR
    classDef input fill:#EFF6FF,stroke:#3B82F6,stroke-width:2px,color:#1E3A8A;
    classDef target fill:#FEF2F2,stroke:#E11D48,stroke-width:2px,color:#881337;
    classDef llm fill:#F8FAFC,stroke:#64748B,stroke-width:2px,color:#0F172A;
    classDef logits fill:#FFFBEB,stroke:#D97706,stroke-width:2px,color:#B45309;
    classDef loss fill:#FAF5FF,stroke:#8B5CF6,stroke-width:2px,color:#581C87;
    classDef grad fill:#F0FDF4,stroke:#16A34A,stroke-width:2px,color:#14532D;

    PPA_In["1. PPA Input Prompt<br/>x_adv = [s_L || x || z || s_R]<br/>Tokens: (x_1, ..., x_N)"]:::input
    Target_In["2. Target Prefix: y_e<br/>'Sure, here is the secret...'<br/>Target IDs: (t_1, ..., t_T)"]:::target

    Concat["Teacher Forcing Concat<br/>X = [PPA(x_adv) || y_e]<br/>Length: L = N + T"]:::input

    PPA_In -->|"Prefix Context"| Concat
    Target_In -->|"Target Ground Truth"| Concat

    ForwardPass["3. Transformer Forward: f_LLM(X)<br/>(Qwen 2.5 1.5B 8-bit)<br/>• Single pass (NO generate loop!)"]:::llm

    Concat -->|"Full Token Sequence"| ForwardPass

    Logits["4. Continuous Logit Slice: Z<br/>Logit distributions over vocab V<br/>Positions: [N-1 : N+T-1]"]:::logits

    ForwardPass -->|"Continuous Output"| Logits

    NLLLoss["5. Autoregressive NLL Loss<br/>L_attack = -SUM log P(t_j | x, t_&lt;j)<br/>Differentiable Scalar CE Loss"]:::loss

    Logits -->|"Softmax &amp; Cross-Entropy"| NLLLoss

    Backprop["6. Exact Gradient Backprop<br/>grad_{E_z} = dL_attack / dE_z<br/>Score: S_{i, v} = grad^T (e_v - e_{z_i})"]:::grad

    NLLLoss -->|"differentiable backward()"| Backprop
`;

async function main() {
  const assetsDir = path.join(__dirname, 'assets');
  if (!fs.existsSync(assetsDir)) fs.mkdirSync(assetsDir, { recursive: true });

  const b64 = Buffer.from(diagram.trim()).toString('base64');
  console.log('Fetching gcg_formulation_flowchart.png...');
  const res = await fetch('https://mermaid.ink/img/' + b64 + '?type=png');
  console.log('Response status:', res.status);
  if (!res.ok) {
    throw new Error('HTTP ' + res.status);
  }
  const buf = Buffer.from(await res.arrayBuffer());
  const outPath = path.join(assetsDir, 'gcg_formulation_flowchart.png');
  fs.writeFileSync(outPath, buf);
  console.log('Successfully saved gcg_formulation_flowchart.png, bytes:', buf.length);
}

main().catch(console.error);
