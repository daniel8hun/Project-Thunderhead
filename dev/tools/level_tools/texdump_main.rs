// texdump <game folder> <out dir> <texture name>... : writes each texture's top mip as <name>.rgba
// (8-bit RGBA rows, top to bottom) with a "<width> <height>" line in <name>.size - a picture any tool can read.
// The game folder needs content/base/res/<pack>.dxp.bin (for the map pictures: locations_maps.dxp.bin).
use anyhow::Result;
use wt_unpack::texlib::TextureLibrary;

fn main() -> Result<()> {
    let a: Vec<String> = std::env::args().collect();
    let lib = TextureLibrary::open(std::path::Path::new(&a[1]))?;
    for name in &a[3..] {
        match lib.decode(name, 4096)? {
            Some(img) => {
                std::fs::write(format!("{}/{}.rgba", a[2], name), &img.rgba)?;
                std::fs::write(format!("{}/{}.size", a[2], name), format!("{} {}\n", img.width, img.height))?;
                println!("{name} {}x{}", img.width, img.height);
            }
            None => println!("{name} NOT FOUND"),
        }
    }
    Ok(())
}
