use base64::{Engine, engine::general_purpose::STANDARD};
use memchr::{memchr, memchr_iter, memmem, memrchr};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{ptr, slice};

const MESSAGE_BYTES: usize = 16 * 1024;
const PREVIEW_BYTES: usize = 192;
static mut INPUT: [u8; MESSAGE_BYTES] = [0; MESSAGE_BYTES];
static mut OUTPUT: [u8; MESSAGE_BYTES] = [0; MESSAGE_BYTES];

#[derive(Deserialize)]
struct Event<'a> {
    api: u32,
    event: &'a str,
    #[serde(borrow)]
    data: EventData<'a>,
    locale: Option<&'a str>,
    #[serde(default)]
    metrics: Metrics,
}

#[derive(Default, Deserialize)]
#[serde(default)]
struct EventData<'a> {
    command: &'a str,
    viewer: &'a str,
    kind: &'a str,
    indoors: Option<bool>,
    points: Vec<[i32; 2]>,
    base64: &'a str,
    truncated: bool,
}

#[derive(Default, Deserialize)]
struct Metrics {
    cpu_percent: Option<f64>,
    memory_available_bytes: Option<f64>,
    memory_total_bytes: Option<f64>,
    disk_available_bytes: Option<f64>,
    disk_total_bytes: Option<f64>,
}

#[unsafe(no_mangle)]
pub extern "C" fn nooken_alloc(len: u32) -> u32 {
    if len as usize > MESSAGE_BYTES {
        return u32::MAX;
    }
    (&raw mut INPUT).cast::<u8>() as u32
}

#[unsafe(no_mangle)]
pub extern "C" fn nooken_event(address: u32, len: u32) -> u64 {
    let input = (&raw const INPUT).cast::<u8>();
    if address != input as u32 || len as usize > MESSAGE_BYTES {
        return 0;
    }

    // Nooken writes to INPUT first and uses a fresh instance for each event.
    let bytes = unsafe { slice::from_raw_parts(input, len as usize) };
    let compact = retain_path_endpoints(bytes);
    let Ok(event) = serde_json::from_slice::<Event>(compact.as_deref().unwrap_or(bytes)) else {
        return 0;
    };
    let Some(reply) = handle(&event) else {
        return 0;
    };
    let Ok(reply) = serde_json::to_vec(&reply) else {
        return 0;
    };
    if reply.len() > MESSAGE_BYTES {
        return 0;
    }

    let output = (&raw mut OUTPUT).cast::<u8>();
    // The length check above keeps this copy inside OUTPUT.
    unsafe { ptr::copy_nonoverlapping(reply.as_ptr(), output, reply.len()) };
    (u64::from(output as u32) << 32) | reply.len() as u64
}

fn retain_path_endpoints(input: &[u8]) -> Option<Vec<u8>> {
    // The host supplies an array of up to 256 integer pairs for a walking
    // event. Keep the two endpoints we use before deserializing the JSON.
    let key = b"\"points\"";
    let field = memmem::find(input, key)? + key.len();
    let pairs = input[field..]
        .trim_ascii_start()
        .strip_prefix(b":")?
        .trim_ascii_start()
        .strip_prefix(b"[")?;
    let first_end = memchr(b']', pairs)? + 1;
    let last_end = memmem::find(pairs, b"]]").or_else(|| {
        memchr_iter(b']', pairs).find(|&end| pairs[end + 1..].trim_ascii_start().starts_with(b"]"))
    })?;
    let last_start = memrchr(b'[', &pairs[..last_end])?;
    if last_start <= first_end {
        return None;
    }
    let prefix_len = input.len() - pairs.len() + first_end;
    let mut compact = input[..prefix_len].to_vec();
    compact.push(b',');
    compact.extend_from_slice(&pairs[last_start..]);
    Some(compact)
}

fn handle(event: &Event) -> Option<Value> {
    if event.api != 2 {
        return None;
    }
    let data = &event.data;
    let portuguese = event.locale == Some("pt_BR");
    let reply = match event.event {
        "enabled" => json!({"notice": "Field Kit is ready."}),
        "command" if data.command == "ping" => {
            json!({"notice": "Signal received.", "sound": "star_chime"})
        }
        "file_open" if data.viewer == "note" => file_preview(data, portuguese),
        "area_entered" => {
            let message = if data.indoors? {
                "Field Kit detected an indoor area."
            } else {
                "Field Kit detected an outdoor area."
            };
            json!({"notice": message})
        }
        "item_used" if !data.kind.is_empty() => {
            json!({"notice": "Field Kit recorded an item interaction."})
        }
        "interval" => json!({"status": metrics_line(&event.metrics, portuguese)}),
        "walking_path_drawn" => {
            let first = data.points.first()?;
            let last = data.points.last()?;
            let dx = f64::from(last[0]) - f64::from(first[0]);
            let dy = f64::from(last[1]) - f64::from(first[1]);
            if dx * dx + dy * dy < 32.0 * 32.0 {
                return None;
            }
            json!({"notice": "Walking drag recorded."})
        }
        _ => return None,
    };
    Some(reply)
}

fn metrics_line(metrics: &Metrics, portuguese: bool) -> String {
    let percent = |value: Option<f64>| match value {
        Some(value) => format!("{:.0}%", value.clamp(0.0, 100.0)),
        None => "—".to_owned(),
    };
    let free_percent = |available: Option<f64>, total: Option<f64>| {
        Some(100.0 * (available? / total.filter(|value| *value > 0.0)?))
    };
    let cpu = metrics.cpu_percent;
    let ram = free_percent(metrics.memory_available_bytes, metrics.memory_total_bytes);
    let disk = free_percent(metrics.disk_available_bytes, metrics.disk_total_bytes);
    if cpu.is_none() && ram.is_none() && disk.is_none() {
        return "Field Kit · Metrics unavailable".to_owned();
    }
    let (free, drive) = if portuguese {
        ("livre", "Disco")
    } else {
        ("free", "Disk")
    };
    format!(
        "CPU {} · RAM {} {free} · {drive} {} {free}",
        percent(cpu),
        percent(ram),
        percent(disk)
    )
}

fn file_preview(data: &EventData, portuguese: bool) -> Value {
    // Base64 represents three bytes with four characters. Decode only the
    // prefix this viewer displays to stay within the event's work budget.
    let end = data.base64.len().min(PREVIEW_BYTES / 3 * 4);
    let bytes = data
        .base64
        .get(..end)
        .and_then(|encoded| STANDARD.decode(encoded).ok());
    let Some(bytes) = bytes else {
        let message = if portuguese {
            "Dados da nota inválidos."
        } else {
            "The note data is invalid."
        };
        return json!({"preview": {"error": message}});
    };
    let mut text: String = String::from_utf8_lossy(&bytes)
        .chars()
        .filter(|&ch| !ch.is_control() || matches!(ch, '\n' | '\t'))
        .collect();
    if data.truncated || end < data.base64.len() {
        text.push_str("\n\n[…]");
    }
    let title = if portuguese {
        "Nota de campo"
    } else {
        "Field note"
    };
    json!({"preview": {"title": title, "text": text}})
}
