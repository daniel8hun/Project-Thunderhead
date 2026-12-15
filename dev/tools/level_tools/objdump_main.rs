// Writes every placed object of a War Thunder level (levels/<map>.bin) as CSV:
// pool name, x, y, z, x axis (3), z axis (3), scale. Uses the wt-unpack library (MIT / Apache-2.0).
use anyhow::{Context, Result};
use std::io::Write;

fn main() -> Result<()> {
    let args: Vec<String> = std::env::args().collect();
    let (src, dst) = (&args[1], &args[2]);
    let raw = std::fs::read(src).with_context(|| src.clone())?;
    let level = wt_unpack::level::Level::parse(&raw)?;
    let mut out = std::io::BufWriter::new(std::fs::File::create(dst)?);
    writeln!(out, "layer,name,x,y,z,ax,ay,az,zx,zy,zz,sy")?;
    let mut n = 0;
    for (li, layer) in level.rendinst_layers()?.iter().enumerate() {
        for inst in layer.instances()? {
            let t = inst.tm;
            let sy = (t[1][0] * t[1][0] + t[1][1] * t[1][1] + t[1][2] * t[1][2]).sqrt();
            writeln!(out, "{},{},{:.2},{:.2},{:.2},{:.4},{:.4},{:.4},{:.4},{:.4},{:.4},{:.4}", li, layer.pools[inst.pool].name,
                     t[3][0], t[3][1], t[3][2], t[0][0], t[0][1], t[0][2], t[2][0], t[2][1], t[2][2], sy)?;
            n += 1;
        }
    }
    eprintln!("{} objects", n);
    Ok(())
}
