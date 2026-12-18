"""Generate 30 controlled multi-voice spoken-audio benchmark clips (.wav + ground-truth manifest).

Data Policy: Synthetic controlled audio fixtures (neural TTS via edge-tts, offline SAPI fallback)
with DSP-spliced mid-clause silences, slowed segments, fillers, and omitted causal links.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import BENCHMARK_AUDIO_DIR, TOPICS_DIR
from app.engine.audio_io import convert_to_wav16k, load_wav_mono

VOICES = [
    ("en-US-GuyNeural", "+0%"),
    ("en-US-AriaNeural", "+4%"),
    ("en-IN-PrabhatNeural", "-4%"),
    ("en-IN-NeerjaNeural", "+0%"),
    ("en-GB-RyanNeural", "-2%"),
    ("en-GB-SoniaNeural", "+5%"),
]

# Carefully authored natural explanations matching each topic's causal DAG.
# Tuple format: (segment_text, node_id_or_None, splice_pause_after_s, slow_factor)
SCRIPTS: dict[str, dict[str, dict]] = {
    "bplus_trees": {
        "fluent": {
            "parts": [
                ("Relational databases store rows on disk pages where slow random disk seeks dominate query time.", 0.35, 1.0),
                ("To pack more keys per page, internal nodes store only separator keys and child pointers without row data, boosting fanout.", 0.35, 1.0),
                ("High fanout keeps the tree shallow and balanced so every lookup takes logarithmic hops with predictable latency.", 0.35, 1.0),
                ("All actual row records reside exclusively at the leaf level at identical depth.", 0.35, 1.0),
                ("Adjacent leaves connect sequentially through a linked list sibling pointer.", 0.35, 1.0),
                ("That lets range queries between two values do one descent and then walk the leaf chain in a sequential scan without backtracking.", 0.35, 1.0),
                ("On insertion overflow, a leaf splits in half and promotes a copy of the split key upward to its parent.", 0.0, 1.0),
            ],
            "labels": {
                "disk_pages": "fluent_covered",
                "internal_keys": "fluent_covered",
                "balanced_height": "fluent_covered",
                "leaf_records": "fluent_covered",
                "linked_leaves": "fluent_covered",
                "range_scan": "fluent_covered",
                "split_promote": "fluent_covered",
            },
            "notes": "Complete fluent explanation covering all 7 B+ tree concepts and causal bridges.",
        },
        "stumble_mid": {
            "parts": [
                ("Relational databases store rows on disk pages where slow random seeks dominate latency.", 0.3, 1.0),
                ("Internal nodes store only", 1.55, 1.0),
                ("uh wait separator keys and child pointers to boost fanout without data.", 0.35, 0.72),
                ("High fanout keeps the balanced tree height shallow for logarithmic predictable lookups.", 0.3, 1.0),
                ("All actual row records live exclusively at the leaf nodes at the bottom.", 0.3, 1.0),
                ("Adjacent leaves connect as a linked list sibling pointer chain.", 0.3, 1.0),
                ("So range queries between values do a single sequential scan walking the leaves.", 0.3, 1.0),
                ("When a leaf overflows during insertion it splits in half and copies the split key upward to its parent.", 0.0, 1.0),
            ],
            "labels": {
                "disk_pages": "fluent_covered",
                "internal_keys": "acoustic_stumble",
                "balanced_height": "fluent_covered",
                "leaf_records": "fluent_covered",
                "linked_leaves": "fluent_covered",
                "range_scan": "fluent_covered",
                "split_promote": "fluent_covered",
            },
            "notes": "1.55s mid-clause pause + filler + 0.72x slowdown injected on internal_keys.",
        },
        "stumble_late": {
            "parts": [
                ("Databases store rows on disk pages where slow disk seeks dominate latency.", 0.3, 1.0),
                ("Internal separator nodes store keys and pointers without row payloads boosting fanout.", 0.3, 1.0),
                ("High fanout produces a balanced shallow tree height with logarithmic lookup hops.", 0.3, 1.0),
                ("Actual row records live strictly in the leaf nodes at the same depth.", 0.3, 1.0),
                ("Leaves connect sequentially through a linked list sibling pointer.", 0.3, 1.0),
                ("For range queries between values we follow the chain in a sequential scan.", 0.3, 1.0),
                ("When insertion hits leaf overflow it", 1.65, 1.0),
                ("um splits in half and copies the split key upward to its parent.", 0.0, 0.70),
            ],
            "labels": {
                "disk_pages": "fluent_covered",
                "internal_keys": "fluent_covered",
                "balanced_height": "fluent_covered",
                "leaf_records": "fluent_covered",
                "linked_leaves": "fluent_covered",
                "range_scan": "fluent_covered",
                "split_promote": "acoustic_stumble",
            },
            "notes": "1.65s mid-clause stall + slowdown on split_promote.",
        },
        "skip_interior": {
            "parts": [
                ("Databases store rows on disk pages where slow seeks dominate latency.", 0.3, 1.0),
                ("Internal separator nodes store keys and pointers without data to raise fanout.", 0.3, 1.0),
                ("Because the tree stays balanced and shallow every lookup reaches the leaf level uniformly.", 0.3, 1.0),
                ("Actual row records reside strictly inside leaf nodes at equal depth.", 0.3, 1.0),
                ("Range queries between two bounds run super quickly without any extra effort.", 0.3, 1.0),
                ("When a leaf overflows on insert it splits in half and copies the split key upward to its parent.", 0.0, 1.0),
            ],
            "labels": {
                "disk_pages": "fluent_covered",
                "internal_keys": "fluent_covered",
                "balanced_height": "fluent_covered",
                "leaf_records": "fluent_covered",
                "linked_leaves": "fluent_skip",
                "range_scan": "fluent_skip",
                "split_promote": "fluent_covered",
            },
            "notes": "Fluent jump skipping linked_leaves between leaf_records and range_scan.",
        },
        "skip_bridge": {
            "parts": [
                ("Databases store rows on disk pages where slow seeks matter.", 0.3, 1.0),
                ("We also have internal nodes for routing.", 0.3, 1.0),
                ("The balanced tree height gives predictable logarithmic lookups.", 0.3, 1.0),
                ("Actual row records sit only in the leaf nodes.", 0.3, 1.0),
                ("Leaves form a linked list sibling pointer chain.", 0.3, 1.0),
                ("Range queries between values scan the leaf chain sequentially without backtracking.", 0.3, 1.0),
                ("Insertion overflow splits a leaf and promotes a copy upward to the parent.", 0.0, 1.0),
            ],
            "labels": {
                "disk_pages": "fluent_covered",
                "internal_keys": "fluent_skip",
                "balanced_height": "fluent_covered",
                "leaf_records": "fluent_covered",
                "linked_leaves": "fluent_covered",
                "range_scan": "fluent_covered",
                "split_promote": "fluent_covered",
            },
            "notes": "Mentions internal_keys smoothly without separator/fanout bridge mechanism.",
        },
        "mixed": {
            "parts": [
                ("Databases store rows on disk pages where random seeks are slow.", 0.3, 1.0),
                ("Internal separator nodes store keys and pointers without row payloads maximizing fanout.", 0.3, 1.0),
                ("That keeps balanced tree height shallow with", 1.5, 1.0),
                ("uh logarithmic hops and predictable latency.", 0.3, 0.72),
                ("Actual row records live strictly inside the leaf nodes.", 0.3, 1.0),
                ("Range queries between values finish quickly without backtracking.", 0.3, 1.0),
                ("On insertion overflow the leaf splits in half and copies the split key upward to its parent.", 0.0, 1.0),
            ],
            "labels": {
                "disk_pages": "fluent_covered",
                "internal_keys": "fluent_covered",
                "balanced_height": "acoustic_stumble",
                "leaf_records": "fluent_covered",
                "linked_leaves": "fluent_skip",
                "range_scan": "fluent_skip",
                "split_promote": "fluent_covered",
            },
            "notes": "Stumble on balanced_height plus fluent skip of linked_leaves.",
        },
    },
    "tcp_congestion": {
        "fluent": {
            "parts": [
                ("TCP senders share bottleneck router queues where sending too fast floods buffers and causes packet drops.", 0.35, 1.0),
                ("To cap unacknowledged bytes in flight, TCP tracks congestion window CWND and receiver window RWND taking the minimum.", 0.35, 1.0),
                ("In Slow Start, CWND doubles every RTT via ACK-clocked exponential growth to probe available bandwidth.", 0.35, 1.0),
                ("Once CWND crosses the ssthresh threshold, TCP switches to Congestion Avoidance for linear additive increase of one MSS per RTT.", 0.35, 1.0),
                ("When three duplicate ACKs arrive, Fast Recovery sets ssthresh to half and halves CWND via multiplicative decrease.", 0.35, 1.0),
                ("If a severe retransmission timeout RTO occurs, ssthresh halves and CWND resets to one MSS restarting Slow Start.", 0.0, 1.0),
            ],
            "labels": {
                "router_queue": "fluent_covered",
                "cwnd_rwnd": "fluent_covered",
                "slow_start": "fluent_covered",
                "ssthresh_ca": "fluent_covered",
                "fast_recovery": "fluent_covered",
                "rto_reset": "fluent_covered",
            },
            "notes": "Fluent complete explanation of all 6 TCP congestion control nodes.",
        },
        "stumble_mid": {
            "parts": [
                ("TCP senders share bottleneck router queues where buffers overflow and packets drop.", 0.3, 1.0),
                ("In-flight bytes are capped by the minimum of CWND and RWND receiver window.", 0.3, 1.0),
                ("In Slow Start CWND", 1.6, 1.0),
                ("um wait doubles every RTT via exponential ACK probing.", 0.3, 0.70),
                ("Crossing ssthresh threshold moves to Congestion Avoidance linear additive increase of one MSS per RTT.", 0.3, 1.0),
                ("Three duplicate ACKs trigger Fast Recovery halving ssthresh and CWND via multiplicative decrease.", 0.3, 1.0),
                ("A retransmission timeout RTO halves ssthresh and resets CWND to one MSS restarting Slow Start.", 0.0, 1.0),
            ],
            "labels": {
                "router_queue": "fluent_covered",
                "cwnd_rwnd": "fluent_covered",
                "slow_start": "acoustic_stumble",
                "ssthresh_ca": "fluent_covered",
                "fast_recovery": "fluent_covered",
                "rto_reset": "fluent_covered",
            },
            "notes": "1.60s mid-clause pause + filler + slowdown on slow_start.",
        },
        "stumble_late": {
            "parts": [
                ("TCP bottleneck router queues overflow and drop packets when senders go too fast.", 0.3, 1.0),
                ("TCP caps bytes in flight using the minimum of CWND and RWND window.", 0.3, 1.0),
                ("In Slow Start CWND doubles every RTT exponentially to probe capacity.", 0.3, 1.0),
                ("After crossing ssthresh threshold, Congestion Avoidance grows linearly by one MSS per RTT.", 0.3, 1.0),
                ("Three duplicate ACKs enter Fast Recovery and halve CWND via multiplicative decrease.", 0.3, 1.0),
                ("If a severe timeout RTO happens it", 1.55, 1.0),
                ("uh resets CWND down to one MSS and restarts Slow Start.", 0.0, 0.72),
            ],
            "labels": {
                "router_queue": "fluent_covered",
                "cwnd_rwnd": "fluent_covered",
                "slow_start": "fluent_covered",
                "ssthresh_ca": "fluent_covered",
                "fast_recovery": "fluent_covered",
                "rto_reset": "acoustic_stumble",
            },
            "notes": "1.55s mid-clause pause + slowdown on rto_reset.",
        },
        "skip_interior": {
            "parts": [
                ("TCP senders share bottleneck router queues where buffers overflow and packets drop.", 0.3, 1.0),
                ("In-flight bytes are capped by the minimum of CWND and RWND window.", 0.3, 1.0),
                ("Then TCP slowly increases linearly by one MSS per RTT after ssthresh threshold in Congestion Avoidance.", 0.3, 1.0),
                ("Three duplicate ACKs enter Fast Recovery halving CWND by multiplicative decrease.", 0.3, 1.0),
                ("And a retransmission timeout RTO resets CWND to one MSS restarting Slow Start.", 0.0, 1.0),
            ],
            "labels": {
                "router_queue": "fluent_covered",
                "cwnd_rwnd": "fluent_covered",
                "slow_start": "fluent_skip",
                "ssthresh_ca": "fluent_covered",
                "fast_recovery": "fluent_covered",
                "rto_reset": "fluent_covered",
            },
            "notes": "Smoothly skips Slow Start exponential phase between cwnd_rwnd and ssthresh_ca.",
        },
        "skip_bridge": {
            "parts": [
                ("Bottleneck router queues overflow and drop packets under heavy traffic.", 0.3, 1.0),
                ("We cap bytes in flight with minimum of CWND and RWND window.", 0.3, 1.0),
                ("In Slow Start TCP doubles CWND every RTT via ACK-clocked exponential growth.", 0.3, 1.0),
                ("After crossing ssthresh threshold Congestion Avoidance adds one MSS linearly per RTT.", 0.3, 1.0),
                ("Sometimes Fast Recovery happens after loss.", 0.3, 1.0),
                ("A timeout RTO resets CWND to one MSS restarting Slow Start.", 0.0, 1.0),
            ],
            "labels": {
                "router_queue": "fluent_covered",
                "cwnd_rwnd": "fluent_covered",
                "slow_start": "fluent_covered",
                "ssthresh_ca": "fluent_covered",
                "fast_recovery": "fluent_skip",
                "rto_reset": "fluent_covered",
            },
            "notes": "Names Fast Recovery smoothly without mentioning 3 duplicate ACKs or halving CWND.",
        },
        "mixed": {
            "parts": [
                ("Bottleneck router queues overflow and drop packets when senders overshoot.", 0.3, 1.0),
                ("Bytes in flight are capped by minimum of CWND and RWND window.", 0.3, 1.0),
                ("Slow Start doubles CWND every RTT exponentially.", 0.3, 1.0),
                ("After ssthresh threshold, Congestion Avoidance", 1.5, 1.0),
                ("um grows linearly adding one MSS per RTT.", 0.3, 0.72),
                ("And a severe timeout RTO resets CWND to one MSS restarting Slow Start.", 0.0, 1.0),
            ],
            "labels": {
                "router_queue": "fluent_covered",
                "cwnd_rwnd": "fluent_covered",
                "slow_start": "fluent_covered",
                "ssthresh_ca": "acoustic_stumble",
                "fast_recovery": "fluent_skip",
                "rto_reset": "fluent_covered",
            },
            "notes": "Acoustic stumble on ssthresh_ca plus fluent skip of fast_recovery.",
        },
    },
    "backpropagation": {
        "fluent": {
            "parts": [
                ("During the forward pass, inputs pass through layer weights and nonlinear activations while caching intermediates.", 0.35, 1.0),
                ("A loss function compares the prediction to the target label returning a differentiable scalar error.", 0.35, 1.0),
                ("Backpropagation applies the chain rule backward multiplying local derivatives by upstream gradients.", 0.35, 1.0),
                ("Dynamic reuse of cached upstream gradients avoids redundant work compared to finite differences.", 0.35, 1.0),
                ("Gradient descent updates every weight by subtracting the learning rate times its gradient.", 0.35, 1.0),
                ("In deep networks, multiplying repeated small saturated derivatives causes vanishing gradients shrinking updates to zero.", 0.0, 1.0),
            ],
            "labels": {
                "forward_pass": "fluent_covered",
                "loss_scalar": "fluent_covered",
                "chain_rule": "fluent_covered",
                "gradient_reuse": "fluent_covered",
                "param_update": "fluent_covered",
                "vanishing_grad": "fluent_covered",
            },
            "notes": "Fluent complete backpropagation explanation.",
        },
        "stumble_mid": {
            "parts": [
                ("The forward pass runs weights and nonlinear activations while caching intermediates.", 0.3, 1.0),
                ("The loss function compares prediction against target label for a scalar error.", 0.3, 1.0),
                ("Then backprop uses the", 1.6, 1.0),
                ("uh wait chain rule backward multiplying local derivatives by upstream gradients.", 0.3, 0.72),
                ("Dynamic reuse of cached upstream deltas avoids redundant finite difference computation.", 0.3, 1.0),
                ("Gradient descent updates weights by subtracting learning rate times the gradient.", 0.3, 1.0),
                ("Repeated small saturated derivatives multiply across deep layers causing vanishing gradients.", 0.0, 1.0),
            ],
            "labels": {
                "forward_pass": "fluent_covered",
                "loss_scalar": "fluent_covered",
                "chain_rule": "acoustic_stumble",
                "gradient_reuse": "fluent_covered",
                "param_update": "fluent_covered",
                "vanishing_grad": "fluent_covered",
            },
            "notes": "1.6s mid-clause pause + filler + slowdown on chain_rule.",
        },
        "stumble_late": {
            "parts": [
                ("The forward pass runs weights and nonlinear activations caching intermediates.", 0.3, 1.0),
                ("The loss function compares prediction and target label giving scalar error.", 0.3, 1.0),
                ("Backprop applies the chain rule backward multiplying local and upstream derivatives.", 0.3, 1.0),
                ("Reusing cached upstream gradients avoids redundant finite difference passes.", 0.3, 1.0),
                ("Gradient descent updates parameters subtracting", 1.55, 1.0),
                ("um learning rate times gradient step in the opposite direction.", 0.3, 0.72),
                ("Multiplying repeated small saturated derivatives causes vanishing gradients in deep layers.", 0.0, 1.0),
            ],
            "labels": {
                "forward_pass": "fluent_covered",
                "loss_scalar": "fluent_covered",
                "chain_rule": "fluent_covered",
                "gradient_reuse": "fluent_covered",
                "param_update": "acoustic_stumble",
                "vanishing_grad": "fluent_covered",
            },
            "notes": "1.55s stall + slowdown on param_update.",
        },
        "skip_interior": {
            "parts": [
                ("The forward pass computes weights and nonlinear activations caching intermediates.", 0.3, 1.0),
                ("The loss function compares prediction to target label giving scalar error.", 0.3, 1.0),
                ("Backprop applies the chain rule backward multiplying local derivatives by upstream gradients.", 0.3, 1.0),
                ("Gradient descent updates each weight subtracting the learning rate times gradient.", 0.3, 1.0),
                ("Repeated small saturated derivatives across deep layers cause vanishing gradients.", 0.0, 1.0),
            ],
            "labels": {
                "forward_pass": "fluent_covered",
                "loss_scalar": "fluent_covered",
                "chain_rule": "fluent_covered",
                "gradient_reuse": "fluent_skip",
                "param_update": "fluent_covered",
                "vanishing_grad": "fluent_covered",
            },
            "notes": "Smoothly skips gradient_reuse.",
        },
        "skip_bridge": {
            "parts": [
                ("The forward pass computes weights and nonlinear activations caching intermediates.", 0.3, 1.0),
                ("Loss compares prediction and target label producing scalar error.", 0.3, 1.0),
                ("Backprop uses the chain rule backward with local and upstream derivatives.", 0.3, 1.0),
                ("Reusing upstream cached gradients avoids redundant computation.", 0.3, 1.0),
                ("Then the network updates weights smoothly.", 0.3, 1.0),
                ("Repeated small saturated derivatives multiply causing vanishing gradients.", 0.0, 1.0),
            ],
            "labels": {
                "forward_pass": "fluent_covered",
                "loss_scalar": "fluent_covered",
                "chain_rule": "fluent_covered",
                "gradient_reuse": "fluent_covered",
                "param_update": "fluent_skip",
                "vanishing_grad": "fluent_covered",
            },
            "notes": "Smoothly skips learning-rate/opposite-gradient bridge mechanism into param_update.",
        },
        "mixed": {
            "parts": [
                ("The forward pass computes weights and nonlinear activations caching intermediates.", 0.3, 1.0),
                ("The loss function compares prediction to target label as a scalar error.", 0.3, 1.0),
                ("Backprop applies the chain rule backward multiplying local derivatives by upstream gradients.", 0.3, 1.0),
                ("Gradient descent updates parameters subtracting learning rate times gradient.", 0.3, 1.0),
                ("Deep layers can suffer", 1.5, 1.0),
                ("uh vanishing gradients shrinking small saturated derivatives to zero.", 0.0, 0.72),
            ],
            "labels": {
                "forward_pass": "fluent_covered",
                "loss_scalar": "fluent_covered",
                "chain_rule": "fluent_covered",
                "gradient_reuse": "fluent_skip",
                "param_update": "fluent_covered",
                "vanishing_grad": "acoustic_stumble",
            },
            "notes": "Skips gradient_reuse and stumbles on vanishing_grad.",
        },
    },
    "os_deadlocks": {
        "fluent": {
            "parts": [
                ("Deadlock happens when two processes stay blocked forever waiting on locks held by each other.", 0.35, 1.0),
                ("Mutual exclusion keeps resources non-shareable and no preemption prevents forcibly reclaiming locks.", 0.35, 1.0),
                ("Under hold and wait, a process keeps one lock while requesting another held resource.", 0.35, 1.0),
                ("Dependencies close into a circular wait cycle inside the wait-for graph.", 0.35, 1.0),
                ("Breaking any single condition such as enforcing global lock ordering prevents deadlock.", 0.35, 1.0),
                ("Otherwise OS avoidance uses Banker's algorithm for safe states or detects cycles and aborts a victim via rollback.", 0.0, 1.0),
            ],
            "labels": {
                "blocked_forever": "fluent_covered",
                "mutual_exclusion": "fluent_covered",
                "hold_and_wait": "fluent_covered",
                "circular_wait": "fluent_covered",
                "break_one": "fluent_covered",
                "avoid_detect": "fluent_covered",
            },
            "notes": "Fluent complete explanation of OS deadlocks.",
        },
        "stumble_mid": {
            "parts": [
                ("Deadlock leaves processes blocked forever waiting on locks.", 0.3, 1.0),
                ("Mutual exclusion makes resources non-shareable with no preemption.", 0.3, 1.0),
                ("Hold and wait lets a process keep one lock while requesting another.", 0.3, 1.0),
                ("This forms a", 1.55, 1.0),
                ("um circular wait closed cycle in the wait-for graph.", 0.3, 0.72),
                ("Enforcing global lock ordering breaks one condition to prevent cycles.", 0.3, 1.0),
                ("Banker's algorithm avoids unsafe states or cycle detection aborts a victim with rollback.", 0.0, 1.0),
            ],
            "labels": {
                "blocked_forever": "fluent_covered",
                "mutual_exclusion": "fluent_covered",
                "hold_and_wait": "fluent_covered",
                "circular_wait": "acoustic_stumble",
                "break_one": "fluent_covered",
                "avoid_detect": "fluent_covered",
            },
            "notes": "1.55s stall + filler on circular_wait.",
        },
        "stumble_late": {
            "parts": [
                ("Deadlock blocks processes forever on mutually held locks.", 0.3, 1.0),
                ("Mutual exclusion keeps locks non-shareable with no preemption.", 0.3, 1.0),
                ("Hold and wait keeps held resources while requesting new ones.", 0.3, 1.0),
                ("Those requests form a circular wait closed cycle in the wait-for graph.", 0.3, 1.0),
                ("Global lock ordering breaks one condition preventing deadlock.", 0.3, 1.0),
                ("For recovery the OS runs", 1.6, 1.0),
                ("uh Banker's algorithm avoidance or cycle detection aborting a victim via rollback.", 0.0, 0.70),
            ],
            "labels": {
                "blocked_forever": "fluent_covered",
                "mutual_exclusion": "fluent_covered",
                "hold_and_wait": "fluent_covered",
                "circular_wait": "fluent_covered",
                "break_one": "fluent_covered",
                "avoid_detect": "acoustic_stumble",
            },
            "notes": "1.6s stall + slowdown on avoid_detect.",
        },
        "skip_interior": {
            "parts": [
                ("Deadlock blocks processes forever on held locks.", 0.3, 1.0),
                ("Mutual exclusion keeps resources exclusive with no preemption.", 0.3, 1.0),
                ("This produces a circular wait closed cycle in the wait-for graph.", 0.3, 1.0),
                ("Enforcing global lock ordering breaks one condition to prevent deadlock.", 0.3, 1.0),
                ("Banker's algorithm avoids unsafe states while detection aborts a victim with rollback.", 0.0, 1.0),
            ],
            "labels": {
                "blocked_forever": "fluent_covered",
                "mutual_exclusion": "fluent_covered",
                "hold_and_wait": "fluent_skip",
                "circular_wait": "fluent_covered",
                "break_one": "fluent_covered",
                "avoid_detect": "fluent_covered",
            },
            "notes": "Fluent skip omitting hold_and_wait.",
        },
        "skip_bridge": {
            "parts": [
                ("Deadlock leaves processes blocked forever waiting on locks.", 0.3, 1.0),
                ("Mutual exclusion makes resources exclusive with no preemption.", 0.3, 1.0),
                ("Hold and wait lets processes keep locks while requesting others.", 0.3, 1.0),
                ("That closes into a circular wait cycle in the wait-for graph.", 0.3, 1.0),
                ("So you prevent deadlock easily.", 0.3, 1.0),
                ("Banker's algorithm avoids unsafe states or detection aborts a victim via rollback.", 0.0, 1.0),
            ],
            "labels": {
                "blocked_forever": "fluent_covered",
                "mutual_exclusion": "fluent_covered",
                "hold_and_wait": "fluent_covered",
                "circular_wait": "fluent_covered",
                "break_one": "fluent_skip",
                "avoid_detect": "fluent_covered",
            },
            "notes": "Mentions prevention without global lock ordering mechanism.",
        },
        "mixed": {
            "parts": [
                ("Deadlock blocks processes forever on mutually held locks.", 0.3, 1.0),
                ("Mutual exclusion is", 1.5, 1.0),
                ("um non-shareable ownership with no preemption allowed.", 0.3, 0.72),
                ("Dependencies close into a circular wait cycle in the wait-for graph.", 0.3, 1.0),
                ("Global lock ordering breaks one condition to prevent cycles.", 0.3, 1.0),
                ("Banker's algorithm avoids unsafe states or detection aborts a victim with rollback.", 0.0, 1.0),
            ],
            "labels": {
                "blocked_forever": "fluent_covered",
                "mutual_exclusion": "acoustic_stumble",
                "hold_and_wait": "fluent_skip",
                "circular_wait": "fluent_covered",
                "break_one": "fluent_covered",
                "avoid_detect": "fluent_covered",
            },
            "notes": "Stumbles on mutual_exclusion and skips hold_and_wait.",
        },
    },
    "jwt_auth": {
        "fluent": {
            "parts": [
                ("Stateful session databases add Redis lookup overhead across distributed microservices.", 0.35, 1.0),
                ("A JWT carries client claims inside three dot-separated parts: header, payload, and signature.", 0.35, 1.0),
                ("Because header and payload are only Base64URL encoded, anyone can decode them so never store secrets or passwords.", 0.35, 1.0),
                ("A cryptographic signature using HMAC or RS256 signs header and payload with the secret private key to block tampering.", 0.35, 1.0),
                ("Any API server can verify the signature and expiration statelessly using the public key without querying a database.", 0.35, 1.0),
                ("Because stateless tokens cannot be revoked centrally before expiry, use short TTL access tokens with revocable refresh tokens.", 0.0, 1.0),
            ],
            "labels": {
                "session_limit": "fluent_covered",
                "jwt_parts": "fluent_covered",
                "base64_not_enc": "fluent_covered",
                "crypto_sig": "fluent_covered",
                "stateless_verify": "fluent_covered",
                "revocation_tradeoff": "fluent_covered",
            },
            "notes": "Fluent complete explanation of JWT auth.",
        },
        "stumble_mid": {
            "parts": [
                ("Stateful sessions create central Redis lookup overhead in microservices.", 0.3, 1.0),
                ("A JWT has three dot-separated parts: header, payload claims, and signature.", 0.3, 1.0),
                ("Header and payload are only Base64URL encoded not encrypted so never put secrets or passwords.", 0.3, 1.0),
                ("Then the server creates a", 1.6, 1.0),
                ("uh wait cryptographic signature with HMAC or RS256 private key against tampering.", 0.3, 0.72),
                ("Any service verifies the signature and expiration statelessly with the public key without a database.", 0.3, 1.0),
                ("Revocation needs short TTL access tokens paired with refresh tokens or a deny-list.", 0.0, 1.0),
            ],
            "labels": {
                "session_limit": "fluent_covered",
                "jwt_parts": "fluent_covered",
                "base64_not_enc": "fluent_covered",
                "crypto_sig": "acoustic_stumble",
                "stateless_verify": "fluent_covered",
                "revocation_tradeoff": "fluent_covered",
            },
            "notes": "1.6s stall + filler on crypto_sig.",
        },
        "stumble_late": {
            "parts": [
                ("Stateful session databases add Redis lookup overhead in distributed microservices.", 0.3, 1.0),
                ("A JWT packs three dot-separated parts: header, payload claims, and signature.", 0.3, 1.0),
                ("Header and payload are Base64URL encoded not encrypted so never hide passwords or secrets.", 0.3, 1.0),
                ("HMAC or RS256 cryptographic signature signs header plus payload with a private key against tampering.", 0.3, 1.0),
                ("Servers verify the signature and expiration statelessly without hitting a database.", 0.3, 1.0),
                ("To support logout revocation we need", 1.55, 1.0),
                ("um short TTL access tokens and rotatable refresh tokens or deny-list.", 0.0, 0.72),
            ],
            "labels": {
                "session_limit": "fluent_covered",
                "jwt_parts": "fluent_covered",
                "base64_not_enc": "fluent_covered",
                "crypto_sig": "fluent_covered",
                "stateless_verify": "fluent_covered",
                "revocation_tradeoff": "acoustic_stumble",
            },
            "notes": "1.55s stall + slowdown on revocation_tradeoff.",
        },
        "skip_interior": {
            "parts": [
                ("Stateful session stores add central Redis lookup overhead in microservices.", 0.3, 1.0),
                ("A JWT holds three dot-separated parts: header, payload claims, and signature.", 0.3, 1.0),
                ("A cryptographic signature using HMAC or RS256 signs header and payload with a private key blocking tampering.", 0.3, 1.0),
                ("Any server verifies signature and expiration statelessly without a database.", 0.3, 1.0),
                ("Logout revocation requires short TTL tokens with rotatable refresh tokens or deny-list.", 0.0, 1.0),
            ],
            "labels": {
                "session_limit": "fluent_covered",
                "jwt_parts": "fluent_covered",
                "base64_not_enc": "fluent_skip",
                "crypto_sig": "fluent_covered",
                "stateless_verify": "fluent_covered",
                "revocation_tradeoff": "fluent_covered",
            },
            "notes": "Fluent skip omitting base64_not_enc warning.",
        },
        "skip_bridge": {
            "parts": [
                ("Stateful session stores add central Redis lookup overhead in microservices.", 0.3, 1.0),
                ("A JWT carries three dot-separated parts: header, payload claims, and signature.", 0.3, 1.0),
                ("Header and payload are Base64URL encoded not encrypted so no secrets or passwords.", 0.3, 1.0),
                ("A cryptographic signature using HMAC or RS256 private key stops tampering.", 0.3, 1.0),
                ("Then services accept the token safely without issues.", 0.3, 1.0),
                ("Revocation needs short TTL access tokens paired with refresh tokens.", 0.0, 1.0),
            ],
            "labels": {
                "session_limit": "fluent_covered",
                "jwt_parts": "fluent_covered",
                "base64_not_enc": "fluent_covered",
                "crypto_sig": "fluent_covered",
                "stateless_verify": "fluent_skip",
                "revocation_tradeoff": "fluent_covered",
            },
            "notes": "Smoothly skips stateless signature+exp verification mechanism.",
        },
        "mixed": {
            "parts": [
                ("Stateful sessions add central Redis lookup overhead across microservices.", 0.3, 1.0),
                ("A JWT packs three dot-separated parts: header, payload claims, and signature.", 0.3, 1.0),
                ("The header and payload are", 1.5, 1.0),
                ("uh only Base64URL encoded not encrypted so anyone can decode secrets.", 0.3, 0.72),
                ("Any API verifies the token statelessly with expiration and no database lookup.", 0.3, 1.0),
                ("Revocation uses short TTL tokens paired with refresh tokens.", 0.0, 1.0),
            ],
            "labels": {
                "session_limit": "fluent_covered",
                "jwt_parts": "fluent_covered",
                "base64_not_enc": "acoustic_stumble",
                "crypto_sig": "fluent_skip",
                "stateless_verify": "fluent_covered",
                "revocation_tradeoff": "fluent_covered",
            },
            "notes": "Stumbles on base64_not_enc and smoothly skips crypto_sig.",
        },
    },
}


async def _synth_edge_tts(text: str, voice: str, rate: str, out_mp3: Path) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text, voice=voice, rate=rate)
    await comm.save(str(out_mp3))


def _synth_sapi_fallback(text: str, out_wav: Path) -> None:
    safe_txt = text.replace("'", "''")
    ps = (
        f"Add-Type -AssemblyName System.Speech; "
        f"$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.SetOutputToWaveFile('{out_wav}'); "
        f"$s.Speak('{safe_txt}'); "
        f"$s.Dispose();"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def _apply_atempo(wav_in: Path, wav_out: Path, factor: float) -> Path:
    if abs(factor - 1.0) < 0.03:
        return wav_in
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(wav_in),
            "-filter:a", f"atempo={factor:.2f}",
            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
            str(wav_out),
        ],
        capture_output=True,
        check=True,
    )
    return wav_out


async def render_parts_to_wav(
    parts: list[tuple[str, float, float]],
    voice: str,
    rate: str,
    output_wav: Path,
    tmp_dir: Path,
) -> tuple[Path, str]:
    tmp_dir.mkdir(parents=True, exist_ok=True)
    arrays: list[np.ndarray] = []
    sr = 16000
    used_voice = voice

    for i, (text, pause_after_s, slow_factor) in enumerate(parts):
        mp3_path = tmp_dir / f"p{i}.mp3"
        raw_wav = tmp_dir / f"p{i}_raw.wav"
        wav_path = tmp_dir / f"p{i}.wav"
        try:
            await _synth_edge_tts(text, voice, rate, mp3_path)
            convert_to_wav16k(mp3_path, raw_wav)
        except Exception:
            used_voice = "windows-sapi-fallback"
            _synth_sapi_fallback(text, raw_wav)
            convert_to_wav16k(raw_wav, tmp_dir / f"p{i}_16k.wav")
            raw_wav = tmp_dir / f"p{i}_16k.wav"

        final_seg = _apply_atempo(raw_wav, wav_path, slow_factor)
        seg_samples, sr = load_wav_mono(final_seg)
        # Trim tiny trailing silence (<0.12s) so injected silence durations are accurate
        abs_s = np.abs(seg_samples)
        nz = np.where(abs_s > 0.008)[0]
        if len(nz) > 0:
            lo = max(0, int(nz[0]) - int(0.03 * sr))
            hi = min(len(seg_samples), int(nz[-1]) + int(0.05 * sr))
            seg_samples = seg_samples[lo:hi]
        arrays.append(seg_samples)
        if pause_after_s > 0:
            arrays.append(np.zeros(int(round(pause_after_s * sr)), dtype=np.float32))

    # Small head/tail padding
    full = np.concatenate([np.zeros(int(0.2 * sr), dtype=np.float32), *arrays, np.zeros(int(0.25 * sr), dtype=np.float32)])
    pcm = (np.clip(full, -1.0, 1.0) * 32767.0).astype(np.int16)
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return output_wav, used_voice


async def main() -> None:
    BENCHMARK_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    tmp_root = BENCHMARK_AUDIO_DIR / "_tmp"
    manifest: list[dict] = []
    clip_num = 0

    for topic_id, variants in SCRIPTS.items():
        for variant_name, spec in variants.items():
            clip_num += 1
            voice, rate = VOICES[(clip_num - 1) % len(VOICES)]
            clip_id = f"BM{clip_num:02d}"
            filename = f"{clip_id}_{topic_id}_{variant_name}.wav"
            out_wav = BENCHMARK_AUDIO_DIR / filename

            if not out_wav.exists():
                print(f"[{clip_id}/30] Rendering {filename} ({voice})...", flush=True)
                _, used_voice = await render_parts_to_wav(
                    spec["parts"], voice, rate, out_wav, tmp_root / clip_id
                )
            else:
                used_voice = voice

            category = (
                "fluent" if variant_name == "fluent"
                else "acoustic_stumble" if variant_name.startswith("stumble")
                else "fluent_skip" if variant_name.startswith("skip")
                else "mixed"
            )
            manifest.append({
                "clip_id": clip_id,
                "topic_id": topic_id,
                "variant": variant_name,
                "category": category,
                "filename": filename,
                "voice": used_voice,
                "ground_truth_nodes": spec["labels"],
                "notes": spec["notes"],
                "is_synthetic": True,
            })

    # Clean tmp chunks
    import shutil
    if tmp_root.exists():
        shutil.rmtree(tmp_root, ignore_errors=True)

    manifest_path = BENCHMARK_AUDIO_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"DONE: Generated {len(manifest)} benchmark WAV clips -> {manifest_path}")


if __name__ == "__main__":
    asyncio.run(main())
