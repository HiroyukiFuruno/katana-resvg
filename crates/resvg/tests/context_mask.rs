// Copyright 2026 the Resvg Authors and the KatanA Authors
// SPDX-License-Identifier: Apache-2.0 OR MIT

use std::path::Path;

fn render_fixture(name: &str, reference: bool) -> Vec<u8> {
    let path = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("tests/tests/painting/context")
        .join(format!("{name}.svg"));
    let tree =
        usvg::Tree::from_data(&std::fs::read(&path).unwrap(), &usvg::Options::default()).unwrap();
    let size = tree.size().to_int_size();
    let expected =
        reference.then(|| tiny_skia::Pixmap::load_png(path.with_extension("png")).unwrap());
    let size = expected.as_ref().map_or(size, |image| {
        tiny_skia::IntSize::from_wh(image.width(), image.height()).unwrap()
    });
    let mut pixmap = tiny_skia::Pixmap::new(size.width(), size.height()).unwrap();
    let transform = tiny_skia::Transform::from_scale(
        size.width() as f32 / tree.size().width(),
        size.height() as f32 / tree.size().height(),
    );
    resvg::render(&tree, transform, &mut pixmap.as_mut());
    if let Some(image) = expected {
        assert!(
            image.data() == pixmap.data(),
            "unexpected pixels for {name}"
        );
    }
    pixmap.data().to_vec()
}

#[test]
fn mask_context_fill_matches_explicit_paint() {
    let context = render_fixture("mask-with-gradient-in-use", false);
    let explicit = render_fixture("mask-with-gradient-explicit", false);
    assert_eq!(context, explicit);
    assert!(context.chunks_exact(4).any(|pixel| pixel[3] != 0));
}

#[test]
fn explicit_mask_matches_reference() {
    render_fixture("mask-with-gradient-explicit", true);
}

#[test]
fn context_mask_matches_reference() {
    render_fixture("mask-with-gradient-in-use", true);
}

#[test]
fn reused_mask_resolves_each_use_independently() {
    let svg = br##"<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="20" height="10">
        <defs>
            <mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="10" height="10">
                <rect width="10" height="10" fill="context-fill"/>
            </mask>
            <rect id="shape" width="10" height="10" mask="url(#m)"/>
        </defs>
        <use xlink:href="#shape" fill="white"/>
        <use x="10" xlink:href="#shape" fill="black"/>
    </svg>"##;
    let tree = usvg::Tree::from_data(svg, &usvg::Options::default()).unwrap();
    let mut pixels = tiny_skia::Pixmap::new(20, 10).unwrap();
    resvg::render(
        &tree,
        tiny_skia::Transform::identity(),
        &mut pixels.as_mut(),
    );
    assert_eq!(pixels.pixel(5, 5).unwrap().alpha(), 255);
    assert_eq!(pixels.pixel(15, 5).unwrap().alpha(), 0);
}
