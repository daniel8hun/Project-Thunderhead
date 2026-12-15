// risize <names.txt> <out.tsv> <pack.grp>... : for each wanted placed-object model found in the packs,
// writes name, pack, bbox min xyz, bbox max xyz (model space, metres). Later packs on the command line win.
use anyhow::Result;
use std::collections::{HashMap, HashSet};
use std::io::Write;
use wt_formats::grp::{class_id, GrpPack};
use wt_unpack::rendinst::RiModel;

fn main() -> Result<()> {
    let a: Vec<String> = std::env::args().collect();
    let want: HashSet<String> = std::fs::read_to_string(&a[1])?.lines().map(|s| s.trim().to_owned()).filter(|s| !s.is_empty()).collect();
    let mut got: HashMap<String, String> = HashMap::new();
    let mut failed = 0;
    for path in &a[3..] {
        let file = std::fs::read(path)?;
        let pack = match GrpPack::parse(&file) { Ok(p) => p, Err(e) => { eprintln!("{path}: {e:?}"); continue } };
        let short = std::path::Path::new(path).file_name().unwrap().to_string_lossy().to_string();
        for r in pack.resources.iter().filter(|r| r.class_id == class_id::REND_INST && want.contains(&r.name)) {
            match RiModel::parse(pack.data(r)) {
                Ok(m) => {
                    let b = m.bbox;
                    got.insert(r.name.clone(), format!("{}\t{}\t{:.2}\t{:.2}\t{:.2}\t{:.2}\t{:.2}\t{:.2}", r.name, short,
                        b[0][0], b[0][1], b[0][2], b[1][0], b[1][1], b[1][2]));
                }
                Err(e) => { failed += 1; eprintln!("{}: {e:#}", r.name) }
            }
        }
    }
    let mut out = std::io::BufWriter::new(std::fs::OpenOptions::new().create(true).append(true).open(&a[2])?);
    for v in got.values() { writeln!(out, "{v}")?; }
    eprintln!("{} sizes, {} failed", got.len(), failed);
    Ok(())
}
