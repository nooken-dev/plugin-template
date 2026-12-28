//! Island Field Kit shows the Nooken SDK events used by a standalone Wasm plugin.

use nooken::{Area, Event, FileOpen, Input, Metrics, Plugin, Preview, Reply, SoundEffect, contribution_ids, export_plugin};

/// File previews show a short prefix to keep the work bounded.
const PREVIEW_BYTES: usize = 192;

contribution_ids! {
    /// Actions declared in the Field Kit manifest.
    enum Command {
        /// Test the beacon's signal.
        Ping = "ping",
    }
}

contribution_ids! {
    /// File viewers declared in the Field Kit manifest.
    enum Viewer {
        /// Open a field note.
        Note = "note",
    }
}

/// The stateless demo plugin.
struct FieldKit;

impl Plugin for FieldKit {
    type Command = Command;
    type Viewer = Viewer;

    fn on_event(input: Input<'_, Command, Viewer>) -> Option<Reply> {
        let portuguese = input.locale.as_deref() == Some("pt_BR");
        let reply = Reply::new();
        Some(match input.event {
            Event::Enabled => reply.notice("Field Kit is ready."),
            Event::Command(Command::Ping) => reply.notice("Signal received.").sound(SoundEffect::StarChime),
            Event::FileOpen(file) => reply.preview(file_preview(&file, portuguese)),
            Event::AreaEntered(area) => reply.notice(match area {
                Area::Indoor => "Field Kit detected an indoor area.",
                Area::Outdoor => "Field Kit detected an outdoor area.",
            }),
            Event::ItemUsed { kind } if !kind.is_empty() => reply.notice("Field Kit recorded an item interaction."),
            Event::ItemUsed { .. } | Event::LocalResponse { .. } => return None,
            Event::Interval => reply.status(metrics_line(input.metrics.unwrap_or_default(), portuguese)),
            Event::WalkingPathDrawn(path) => {
                let (start, end) = path.endpoints()?;
                let horizontal = f64::from(end.x) - f64::from(start.x);
                let vertical = f64::from(end.y) - f64::from(start.y);
                if horizontal * horizontal + vertical * vertical < 32.0 * 32.0 {
                    return None;
                }
                reply.notice("Walking drag recorded.")
            }
        })
    }
}

/// Format the available system readings in the player's language.
fn metrics_line(metrics: Metrics, portuguese: bool) -> String {
    let percent = |value: Option<f64>| match value {
        Some(value) => format!("{:.0}%", value.clamp(0.0, 100.0)),
        None => "—".to_owned(),
    };
    let free_percent = |available: Option<f64>, total: Option<f64>| Some(100.0 * (available? / total.filter(|value| *value > 0.0)?));
    let cpu = metrics.cpu_percent;
    let memory = free_percent(metrics.memory_available_bytes, metrics.memory_total_bytes);
    let disk = free_percent(metrics.disk_available_bytes, metrics.disk_total_bytes);
    if cpu.is_none() && memory.is_none() && disk.is_none() {
        return "Field Kit · Metrics unavailable".to_owned();
    }
    let (free, drive) = if portuguese { ("livre", "Disco") } else { ("free", "Disk") };
    format!(
        "CPU {} · RAM {} {free} · {drive} {} {free}",
        percent(cpu),
        percent(memory),
        percent(disk)
    )
}

/// Turn the requested prefix into plain text for the host's file viewer.
fn file_preview(file: &FileOpen<'_, Viewer>, portuguese: bool) -> Preview {
    let Ok(sample) = file.sample_prefix(PREVIEW_BYTES) else {
        let error = if portuguese {
            "Dados da nota inválidos."
        } else {
            "The note data is invalid."
        };
        return Preview::Error { error: error.to_owned() };
    };
    let mut text: String = String::from_utf8_lossy(&sample.bytes)
        .chars()
        .filter(|&character| !character.is_control() || matches!(character, '\n' | '\t'))
        .collect();
    if sample.truncated {
        text.push_str("\n\n[…]");
    }
    let title = if portuguese { "Nota de campo" } else { "Field note" };
    Preview::Text {
        title: Some(title.to_owned()),
        text,
    }
}

export_plugin!(FieldKit);
